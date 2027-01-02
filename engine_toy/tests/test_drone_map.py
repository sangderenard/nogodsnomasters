"""Measured surface topology and the sensor-to-Phong boundary."""
from io import BytesIO
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from drone_map import Survey
from drone_map_phong import sensor_asset


def frame():
    y,x = np.mgrid[-2:3,-2:3]*.01
    p = np.stack([x,y,np.ones_like(x)],axis=-1)[None]
    d = np.linalg.norm(p,axis=-1)
    ray = p/d[...,None]
    response = np.array([.035,.25,.8,.1,.98])
    return dict(heads=np.array(["front"]),turn_deg=np.zeros(2),
                origin_m=np.zeros((1,3)),direction=ray,active=np.ones(d.shape,bool),
                range_m=d,aperture_m=np.array([.0042]),bands_nm=np.array([632.8,532.,450.,850.,365.]),
                return_fraction=response*(.0042/d[...,None])**2*ray[...,2:3])


def test_equal_bearings_update_one_surface_and_all_bands():
    stream = Survey()
    first = frame()
    stream.update(first)
    second = frame()
    second["return_fraction"] *= .5
    stream.update(second)
    buffer = BytesIO()
    stream.save(buffer)
    buffer.seek(0)
    with np.load(buffer) as model:
        assert len(model["triangles"])==2
        assert np.all(model["samples"]==2)
        assert model["points_m"].dtype==model["response"].dtype==np.float64
        expected = .75*np.array([.035,.25,.8,.1,.98])
        np.testing.assert_allclose(model["response"],np.stack([expected,expected]))


def test_missing_and_discontinuous_sites_leave_holes():
    for invalid in (np.nan,3.):
        data = frame()
        data["range_m"][0,2,2] = invalid
        stream = Survey()
        stream.update(data)
        assert stream.history[0]["supported_quads"]==12


def test_phong_rows_do_not_quantize_or_assign_missing_colour():
    # Two returns distinct in binary64 and identical in binary32.
    rgb = np.array([.030346797365428304,.030400149500180607,.034584270119867436])
    shifted = np.nextafter(rgb,1.)
    assert np.array_equal(rgb.astype("f"),shifted.astype("f"))
    spectra = np.array([[*rgb,.05,.1],[*shifted,.05,.1],[*rgb,.88,.75],[np.nan]*5])
    survey = dict(points_m=np.eye(3),triangles=np.tile([0,1,2],(4,1)),
                  response=spectra,bands_nm=frame()["bands_nm"])
    assets = dict(material_index={"reference_gray18_matte":0},
                  materials={k:dict(records=1,floats_per_record=16,data=[0.]*16) for k in ("pbr","phong")})
    asset,_,rows = sensor_asset(survey,assets)
    assert len(rows["rgb"])==3
    np.testing.assert_array_equal(rows["face_id"],[0,1,2])
    np.testing.assert_array_equal(rows["rgb"][rows["material_id"]],spectra[:3,:3])
    np.testing.assert_array_equal(rows["spectral_response"][rows["material_id"]],spectra[:3])
    assert len(asset["geometry"]["material_ids"])==3


