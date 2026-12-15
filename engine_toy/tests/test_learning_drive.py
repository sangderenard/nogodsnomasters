"""The rack and the live Fabricator stock chip use the same bounded reply."""
from zipfile import ZipFile

import numpy as np
import pytest

from learning_chips import drive_batches


def test_drive_examples_and_zip_are_lossless(tmp_path):
    packets=list(drive_batches(tmp_path))
    assert len(packets)==1 and len(packets[0])<384
    root=tmp_path/"datasets"
    samples=sorted((root/"learning").glob("*.npz"))
    with ZipFile(root/"learning.zip","w") as archive:
        for sample in reversed(samples):
            archive.write(sample,sample.name)
    assert list(drive_batches(tmp_path))==packets
    actual=np.frombuffer(bytes.fromhex(packets[0].removeprefix("OK ")),dtype=">f8")
    expected=[]
    for name in ("x","target"):
        for sample in samples:
            with np.load(sample) as batch:
                expected.extend(batch[name].flat)
    np.testing.assert_array_equal(actual,expected)


def test_drive_preserves_user_files_and_rejects_incomplete_batches(tmp_path):
    folder=tmp_path/"datasets"/"learning"
    folder.mkdir(parents=True)
    assert not list(drive_batches(tmp_path))
    np.savez(folder/"one.npz",x=np.ones((2,3)),target=np.zeros((2,2)))
    with pytest.raises(ValueError,match="pairs"):
        list(drive_batches(tmp_path))
    np.savez(folder/"two.npz",x=np.zeros((2,3)),target=np.full((2,2),np.nan))
    with pytest.raises(ValueError,match="finite"):
        list(drive_batches(tmp_path))
