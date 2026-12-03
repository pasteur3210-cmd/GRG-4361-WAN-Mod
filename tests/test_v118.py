"""V1.1.8 identity gate and no-write regressions."""
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import MagicMock
import pytest

from device_identity import parse_actual_identity, ensure_device_matches
from wan_tool import WanSession, check_identity

MAC = '3872C0112255'
GPON = 'CMTDC0112255'
OTHER_MAC = '1C6499ABE129'
OTHER_GPON = 'CMTD99ABE129'


def pages(mac=MAC, gpon=GPON):
    return (f'<table><tr><th>MAC Address</th><td>{mac}</td></tr></table>',
            f'<table><tr><th>Serial Number</th><td>{gpon}</td></tr></table>')


def fake_client(mac=MAC, gpon=GPON):
    status, gpon_page = pages(mac, gpon)
    client = MagicMock()
    client._get.side_effect = lambda path: SimpleNamespace(status_code=200,
        text=status if path=='status.asp' else gpon_page)
    return client


def test_parse_actual_identity_from_fqc_format():
    assert parse_actual_identity(*pages('38:72:C0:11:22:55','cmtdc0112255')) == (MAC, GPON)


def test_scan_a_connected_b_is_blocked():
    with pytest.raises(ValueError, match='MISMATCH'):
        ensure_device_matches(fake_client(OTHER_MAC, OTHER_GPON),MAC,GPON)


def test_malformed_or_inconsistent_actual_identity_fails_closed():
    with pytest.raises(ValueError, match='READ ERROR'):
        parse_actual_identity(*pages('bad',GPON))
    with pytest.raises(ValueError, match='MISMATCH'):
        parse_actual_identity(*pages(MAC,OTHER_GPON))


def test_read_blocks_wrong_device_before_wan_read(tmp_path, monkeypatch):
    import wan_tool
    session = WanSession('192.168.1.1','root','',output_dir=tmp_path,mac=MAC,gpon_sn=GPON)
    session.client = fake_client(OTHER_MAC,OTHER_GPON)
    monkeypatch.setattr(wan_tool,'read_wan',MagicMock())
    with pytest.raises(ValueError, match='MISMATCH'):
        session.read()
    wan_tool.read_wan.assert_not_called()
    assert session.client._post.call_count == 0


def test_apply_rechecks_identity_before_post(tmp_path, monkeypatch):
    import wan_tool
    session=WanSession('192.168.1.1','root','',output_dir=tmp_path,mac=MAC,gpon_sn=GPON)
    session.client=fake_client(OTHER_MAC,OTHER_GPON)
    session.before_wan=object();session.html='previous';session.identity_verified=True
    monkeypatch.setattr(wan_tool,'read_wan',MagicMock())
    with pytest.raises(ValueError, match='MISMATCH'):
        session.apply_experimental('APPLY nas0_0')
    wan_tool.read_wan.assert_not_called()
    session.client._post.assert_not_called()


def test_apply_blocks_already_configured_before_post(tmp_path, monkeypatch):
    import wan_tool
    session=WanSession('192.168.1.1','root','',output_dir=tmp_path,mac=MAC,gpon_sn=GPON)
    session.client=fake_client()
    session.before_wan=object();session.html='prior';session.identity_verified=True
    session.snapshot_before={'nas0_0':{'x':1}}
    conf=SimpleNamespace(name='nas0_0')
    monkeypatch.setattr(wan_tool,'read_wan',lambda client: ([conf],'token','html'))
    monkeypatch.setattr(wan_tool,'config_values',lambda conf:{'x':1})
    monkeypatch.setattr(wan_tool,'extended_comparison',lambda *args:{'x':{'status':'MATCH','current':'1','target':'1'}})
    monkeypatch.setattr(wan_tool,'compare_basic',lambda *args:{})
    with pytest.raises(ValueError, match='ALREADY CONFIGURED'):
        session.apply_experimental('APPLY nas0_0')
    session.client._post.assert_not_called()


def test_default_verify_identity_error_does_not_record_pass(tmp_path, monkeypatch):
    import default_verify
    from unified_store import read_rows
    from default_verify import verify
    monkeypatch.setattr(default_verify,'install_reference_if_missing',lambda folder: None)
    monkeypatch.setattr(default_verify,'load_baseline',lambda folder:{'interfaces':{'nas0_0':{}},'sha256':'sha'})
    monkeypatch.setattr(default_verify,'snapshot',lambda *args,**kw: (_ for _ in ()).throw(ValueError('DEVICE IDENTITY MISMATCH')))
    with pytest.raises(ValueError,match='MISMATCH'):
        verify(tmp_path,'192.168.1.1','root','',MAC,GPON,'QA','Production')
    from unified_store import read_rows
    assert not read_rows(tmp_path, 3), 'A blocked identity must never create Default PASS'
    assert read_rows(tmp_path, 2)[-1]['Stage'] == 'IDENTITY'
    assert read_rows(tmp_path, 2)[-1]['Result'] == 'FAIL'


def test_previous_successful_batch_apply_blocks_production_rewrite(tmp_path, monkeypatch):
    import wan_tool
    from unified_store import add_history
    session=WanSession('192.168.1.1','root','',output_dir=tmp_path,mac=MAC,gpon_sn=GPON,mode='Production')
    session.client=fake_client()
    session.before_wan=object();session.html='prior';session.identity_verified=True
    session.snapshot_before={'nas0_0':{'x':1}}
    conf=SimpleNamespace(name='nas0_0')
    monkeypatch.setattr(wan_tool,'read_wan',lambda client: ([conf],'token','html'))
    monkeypatch.setattr(wan_tool,'config_values',lambda conf:{'x':1})
    monkeypatch.setattr(wan_tool,'extended_comparison',lambda *args:{'x':{'status':'DIFF','current':'0','target':'1'}})
    monkeypatch.setattr(wan_tool,'compare_basic',lambda *args:{})
    add_history(tmp_path,'V1.1.8','Production','192.168.1.1','APPLY','OK',MAC,GPON,'192.168.2.121','QA','previous completed')
    with pytest.raises(ValueError,match='DUPLICATE DUT'):
        session.apply_experimental('APPLY nas0_0')
    session.client._post.assert_not_called()
