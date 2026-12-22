"""Reduced native compiler fixture for the exact Engine Sim ray columns.
Run from canonical Turing with PYTHONPATH including engine_toy and Turing.
The full pose/instance stream and ordered per-part entry/exit owner are deliberately
outside this first native numerical query fixture.
"""
import inspect
import ast
from pathlib import Path
import numpy as np
import pytest
from engine_rays import ray_triangle_columns
from src.common.tensors.accelerator_backends.c_backend_llvm_ssa import c_backend_repository_ssa_reference
from src.compiler.extraction_contract import ExtractionContract
from src.compiler.fortran_c_shell import lower_ast_source_to_ssa
from src.compiler.identity_concordance import CorrelationTable
from src.compiler.ssa_llvm_backend import emit_ssa_function_to_llvm,compile_artifact,prepare_artifact_execution


@pytest.mark.parametrize("direction,e2", [
    (np.array((1., 0., 0.)),
     np.array(((0., 0., 2.), (0., 2., 0.), (1., 0., 0.), (2., 3., 4.)))),
    (np.array((1., 2., 3.)), np.array((4., 5., 6.))),
    (np.array(((1., 2., 3.), (2., 3., 4.))),
     np.array(((4., 5., 6.), (5., 6., 7.)))),
])
def test_exact_ray_cross_native(tmp_path, direction, e2):
    # Reduce the exact first authored ray operation, without substituting its
    # numerical implementation, to isolate the missing PlanLine dtype proof.
    source=ast.parse(inspect.getsource(ray_triangle_columns))
    authored=next(node for node in source.body[0].body if isinstance(node,ast.Assign))
    reduced=ast.parse("def ray_cross(direction, e2):\n    p=None\n    return p\n")
    reduced.body[0].body[0].value=authored.value
    code=ast.unparse(ast.fix_missing_locations(reduced))
    values={"direction":direction,"e2":e2}
    contract=ExtractionContract(Path('extraction_contracts/program_extraction.yaml')).with_program_abi({
        'records':{},'bindings':[], 'values':[
            {'function':'ray_cross','parameter':name,'storage':'span','dtype':'float64','rank':value.ndim,
             'shape':list(value.shape),'python_type':'numpy.ndarray'} for name,value in values.items()]})
    module,_,exports=lower_ast_source_to_ssa(code,'ray_cross',name='native_engine_ray_cross',
        extraction_contract=contract,python_bindings={'np':np},tensor_ssa_reference=c_backend_repository_ssa_reference(),
        progress=lambda _:None,progress_bars=False)
    assert not CorrelationTable.build(module).findings(module)
    artifact=emit_ssa_function_to_llvm(module,exports[0]);assert artifact.complete,artifact.shortfalls
    native=compile_artifact(artifact,directory=tmp_path/'existing_ray_cross')
    root=module.functions[exports[0]];names=dict(root.metadata['parameter_names'])
    assert not any(value.accounting.get("native_type_tag_for_value_id") is not None
                   for value in root.args)
    outputs=[int(value) for _,value in root.metadata['named_outputs']]
    run=prepare_artifact_execution(native,{names[name]:value for name,value in values.items()}).run()
    assert len(outputs)==1
    np.testing.assert_array_equal(run.buffers[outputs[0]],np.cross(values["direction"],values["e2"]))


def test_existing_ray_columns_native(tmp_path):
    # Three generic geometric faces: hit, miss, parallel. All authored geometry
    # rows are actual inputs to the existing intersection function.
    v0=np.array(((1.,-1.,-1.),(2.,3.,3.),(0.,-1.,-1.)))
    e1=np.array(((0.,2.,0.),(0.,2.,0.),(1.,0.,0.)))
    e2=np.array(((0.,0.,2.),(0.,0.,2.),(0.,2.,0.)))
    values={'v0':v0,'e1':e1,'e2':e2,'origin':np.zeros(3),'direction':np.array((1.,0.,0.)),
            't_min':np.asarray(1.e-6)}
    contract=ExtractionContract(Path('extraction_contracts/program_extraction.yaml')).with_program_abi({
        'records':{},'bindings':[], 'values':[
            {'function':'ray_triangle_columns','parameter':name,'storage':'span' if value.ndim else 'scalar',
             'dtype':'float64','rank':value.ndim,'shape':list(value.shape),
             'python_type':'numpy.ndarray' if value.ndim else 'builtins.float'}
            for name,value in values.items()]})
    module,_,exports=lower_ast_source_to_ssa(inspect.getsource(ray_triangle_columns),'ray_triangle_columns',
        name='native_engine_ray_columns',extraction_contract=contract,python_bindings={'np':np},
        tensor_ssa_reference=c_backend_repository_ssa_reference(),progress=lambda _:None,progress_bars=False)
    assert not CorrelationTable.build(module).findings(module)
    artifact=emit_ssa_function_to_llvm(module,exports[0])
    assert artifact.complete,artifact.shortfalls
    native=compile_artifact(artifact,directory=tmp_path/'existing_ray_columns')
    root=module.functions[exports[0]]
    names=dict(root.metadata['parameter_names'])
    assert not any(value.accounting.get("native_type_tag_for_value_id") is not None
                   for value in root.args)
    output_ids=[int(value) for _,value in root.metadata['named_outputs']]
    expected=ray_triangle_columns(**values)
    run=prepare_artifact_execution(native,{names[name]:value for name,value in values.items()}).run()
    for output,reference in zip(output_ids,expected,strict=True):
        np.testing.assert_array_equal(run.buffers[output],reference)
