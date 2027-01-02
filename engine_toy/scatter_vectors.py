"""Calibrated mirror points (w=1) and directions (w=0) under one rigid head pose."""
import inspect
import numpy as np


def ray_vectors(local, pose):
    world = local @ pose
    return world


class VectorDispenser:
    """Bind one fixed optical calibration to a reusable Turing LLVM span."""
    def __init__(self, origins, directions, directory):
        from compile_contract import PROGRAM_EXTRACTION
        from src.common.tensors.accelerator_backends.c_backend_llvm_ssa import c_backend_repository_ssa_reference
        from src.compiler.extraction_contract import ExtractionContract
        from src.compiler.fortran_c_shell import lower_ast_source_to_ssa
        from src.compiler.ssa_llvm_backend import (compile_artifact, emit_ssa_function_to_llvm,
                                                    prepare_artifact_execution)

        if origins.shape != directions.shape or origins.shape[-1] != 3:
            raise ValueError("Each ray needs an origin and direction")
        self.shape = origins.shape
        local = np.zeros((origins.size//3, 2, 4), dtype=np.float64)
        local[:,0,:3] = origins.reshape(-1,3)
        local[:,0,3] = 1.
        local[:,1,:3] = directions.reshape(-1,3)
        values = {"local":local.reshape(-1,4), "pose":np.eye(4)[:,:3].copy()}
        contract = ExtractionContract(PROGRAM_EXTRACTION).with_program_abi({
            "records":{}, "bindings":[], "values":[
                dict(function="ray_vectors", parameter=k, storage="span", dtype="float64",
                     rank=v.ndim, shape=list(v.shape), python_type="numpy.ndarray")
                for k,v in values.items()]})
        module, _, exports = lower_ast_source_to_ssa(inspect.getsource(ray_vectors), "ray_vectors",
            name="scatter_mirror_vectors", extraction_contract=contract,
            tensor_ssa_reference=c_backend_repository_ssa_reference(), progress_bars=False, progress=lambda _:None)
        artifact = compile_artifact(emit_ssa_function_to_llvm(module, exports[0]), directory=directory)
        root = module.functions[exports[0]]
        names = dict(root.metadata["parameter_names"])
        self.result, = (int(k) for _,k in root.metadata["named_outputs"])
        self.execution = prepare_artifact_execution(artifact, {names[k]:v for k,v in values.items()})
        self.pose = self.execution.buffers[names["pose"]]

    def emit(self, rotation, translation):
        """The result view is reused by the next request. Apply translation only to points."""
        r = np.asarray(rotation, dtype=float)
        if (r.shape != (3,3) or not np.allclose(r.T @ r,np.eye(3)) or np.linalg.det(r) <= 0
                or np.shape(translation) != (3,) or not np.isfinite(translation).all()):
            raise ValueError("Expected a rigid head pose")
        self.pose[:3] = r.T
        self.pose[3] = translation
        return self.execution.run().buffers[self.result].reshape(*self.shape[:-1],6)
