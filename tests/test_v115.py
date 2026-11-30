"""V1.1.6 batch completion regression and compatibility tests."""
import json
import pytest
from zipfile import ZipFile
from unified_store import ensure_workbook, add_history, add_default_verification, read_rows, workbook_path, HEADERS
from batch_tracker import summary, record_reset
from batch_manager import new_batch, close_batch, active_batch, expected_units, is_closed

MAC='3872C0112255';GPON='CMTDC0112255';IP='192.168.2.121';HOST='192.168.1.1'

def apply(folder, mac=MAC, gpon=GPON, ip=IP):
    add_history(folder,'V1.1.6','Production',HOST,'APPLY','OK',mac,gpon,ip,'OP1','19/19 MATCH')

def verify(folder, result='PASS'):
    add_default_verification(folder,'V1.1.6','Production',HOST,MAC,GPON,'OP1',result,
       {'MATCH':57 if result=='PASS' else 56,'DIFF':0 if result=='PASS' else 1,'UNKNOWN':0},'golden-hash','test',
       [('nas0_0','vid','7','7' if result=='PASS' else '160','MATCH' if result=='PASS' else 'DIFF')])

def test_missing_units_and_default_pending_block_batch_close(tmp_path):
    folder=new_batch(tmp_path/'records','MP001','OP1',True,expected_count=2)
    apply(folder)
    status=summary(folder,2)
    assert status['registered']==1 and status['unregistered']==1
    assert status['rows'][0]['Default']=='PENDING'
    assert not status['complete']
    with pytest.raises(ValueError,match='HOLD'):close_batch(folder,'QA')
    with ZipFile(workbook_path(folder)) as z:
        assert z.testzip() is None
        assert 'xl/worksheets/sheet6.xml' in z.namelist()
    assert read_rows(folder,5)[0]['Final']=='HOLD'
    assert 'Run-In' not in HEADERS[5]

def test_reset_and_default_are_only_downstream_requirements(tmp_path):
    folder=new_batch(tmp_path/'records','MP002','OP1',True,expected_count=1)
    apply(folder)
    with pytest.raises(ValueError):record_reset(folder,'000000000000','CMTD00000000','OP1',HOST,'Production')
    record_reset(folder,MAC,GPON,'OP1',HOST,'Production')
    verify(folder)
    r=summary(folder,1)['rows'][0]
    assert r['Reset']=='YES' and r['Default']=='PASS' and r['Final']=='PASS'
    assert summary(folder,1)['complete']

def test_independent_reopen_and_completion(tmp_path):
    root=tmp_path/'records';folder=new_batch(root,'MP003','OP1',True,expected_count=1)
    apply(folder)
    record_reset(folder,MAC,GPON,'OP1',HOST,'Production');verify(folder)
    assert active_batch(root)[1]==folder
    assert summary(active_batch(root)[1],expected_units(folder))['complete']
    assert read_rows(folder,5)[0]['Final']=='PASS'
    close_batch(folder,'QA')
    assert is_closed(folder)
    receipt=json.loads((folder/'batch_close.json').read_text())
    assert receipt['status']=='COMPLETED'
    with pytest.raises(ValueError,match='already closed'):close_batch(folder,'QA')

def test_new_apply_invalidates_old_reset_and_default(tmp_path):
    folder=new_batch(tmp_path/'records','MP004','OP1',True,expected_count=1)
    apply(folder)
    record_reset(folder,MAC,GPON,'OP1',HOST,'Production');verify(folder)
    assert summary(folder,1)['complete']
    apply(folder)
    row=summary(folder,1)['rows'][0]
    assert row['Reset']=='PENDING' and row['Default']=='PENDING' and row['Final']=='HOLD'

def test_qa_exception_needed_for_unfinished_batch(tmp_path):
    root=tmp_path/'records';a=new_batch(root,'MP005','OP1',True,expected_count=1)
    apply(a)
    with pytest.raises(ValueError,match='QA reviewer'):
        new_batch(root,'MP006','OP1',True,enforce_gate=True)
    with pytest.raises(ValueError,match='differ'):
        new_batch(root,'MP006','OP1',True,enforce_gate=True,qa_reviewer='OP1',hold_reason='urgent')
    b=new_batch(root,'MP006','OP1',True,enforce_gate=True,qa_reviewer='QA2',hold_reason='Shift change')
    assert b.exists() and not is_closed(a)
    assert json.loads((a/'batch_hold_exception.json').read_text())['reason']=='Shift change'

def test_upgrade_old_five_sheet_workbook_to_six(tmp_path):
    folder=tmp_path/'records';path=ensure_workbook(folder)
    import zipfile,os
    old=folder/'old.xlsx'
    with zipfile.ZipFile(path) as zin,zipfile.ZipFile(old,'w') as zout:
        for item in zin.infolist():
            if item.filename=='xl/worksheets/sheet6.xml':continue
            zout.writestr(item,zin.read(item.filename))
    os.replace(old,path)
    ensure_workbook(folder)
    with ZipFile(path) as z:assert 'xl/worksheets/sheet6.xml' in z.namelist()

def test_expected_quantity_migration_frozen_once(tmp_path):
    from batch_manager import set_expected_units
    folder=new_batch(tmp_path/'records','OLDER','OP1',True,expected_count=3)
    info=folder/'batch_info.json';data=json.loads(info.read_text());data.pop('expected_units');info.write_text(json.dumps(data))
    assert expected_units(folder) is None
    with pytest.raises(ValueError,match='HOLD'):close_batch(folder,'QA')
    set_expected_units(folder,2,'OP1')
    assert expected_units(folder)==2
    with pytest.raises(ValueError,match='frozen'):set_expected_units(folder,3,'OP1')

def test_legacy_runin_events_ignored_for_completion(tmp_path):
    folder=new_batch(tmp_path/'records','RUNLEGACY','OP1',True,expected_count=1)
    apply(folder)
    add_history(folder,'V1.1.5','Production',HOST,'RUNIN_ATTEST','FAIL',MAC,GPON,'','OP1','legacy Run-In fail')
    record_reset(folder,MAC,GPON,'OP1',HOST,'Production');verify(folder)
    assert summary(folder,1)['complete']
    assert 'Run-In' not in summary(folder,1)['rows'][0]
    with pytest.raises(ValueError,match='not registered'):
        record_reset(folder,'000000000000',GPON,'OP1',HOST,'Production')

def test_completion_requires_distinct_qa_reviewer(tmp_path):
    folder=new_batch(tmp_path/'records','QA001','OP1',True,expected_count=1)
    apply(folder);record_reset(folder,MAC,GPON,'OP1',HOST,'Production');verify(folder)
    with pytest.raises(ValueError,match='differ'):close_batch(folder,'OP1')
    close_batch(folder,'QA2')
    with pytest.raises(ValueError,match='completed'):record_reset(folder,MAC,GPON,'OP1',HOST,'Production')

def test_legacy_six_sheet_summary_migrates_without_corrupting_history(tmp_path):
    from unified_store import _write,_read
    from xml.etree import ElementTree as ET
    from unified_store import NS,_sheet_xml
    import zipfile,os
    folder=tmp_path/'records';path=ensure_workbook(folder)
    apply(folder)
    before=read_rows(folder,2)
    old_headers=['MAC','GPON SN','Target IP','WAN','Run-In','Reset','Default','Final','WAN Time','Run-In Evidence','Default Time','Notes']
    xml=_sheet_xml([old_headers,[MAC,GPON,IP,'OK','FAIL','YES','PASS','HOLD','time','evidence','later','legacy note']])
    old=folder/'old.xlsx'
    with zipfile.ZipFile(path) as zin,zipfile.ZipFile(old,'w') as zout:
        for item in zin.infolist():
            zout.writestr(item,xml if item.filename=='xl/worksheets/sheet6.xml' else zin.read(item.filename))
    os.replace(old,path)
    raw=_read(path)[5][1]
    assert raw[4]=='YES' and raw[5]=='PASS' and raw[9]=='legacy note'
    ensure_workbook(folder)
    assert read_rows(folder,2)==before
    assert read_rows(folder,5)[0]['WAN']=='OK'
    assert 'Run-In' not in read_rows(folder,5)[0]
    with ZipFile(path) as z: assert z.testzip() is None
