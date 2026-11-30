"""Per-DUT release gate calculated from append-only test events.

No Reset action is inferred from a Golden comparison. Run-In is handled by
a separate tool and is not a prerequisite for WAN batch completion.
Any new WAN APPLY invalidates the previous cycle's Reset/Default checks.
"""
from datetime import datetime
from unified_store import add_history, read_rows

VERSION='V1.1.6'

def canonical_mac(v):
    return ''.join(c for c in str(v).upper() if c in '0123456789ABCDEF')

def canonical_gpon(v):
    return str(v).strip().upper()

def rows_from_history(history):
    devices={}
    for i,rec in enumerate(history):
        mac,gpon=canonical_mac(rec.get('MAC','')),canonical_gpon(rec.get('GPON SN',''))
        if not mac or not gpon:continue
        key=(mac,gpon)
        stage=rec.get('Stage','');result=rec.get('Result','')
        if stage=='APPLY' and result=='OK':
            # A new successful WAN write is a new cycle; downstream checks from
            # an older cycle no longer count, even for the same physical DUT.
            devices[key]={'MAC':mac,'GPON SN':gpon,'Target IP':rec.get('Target IP',''),
                          'WAN':'OK','Reset':'PENDING',
                          'Default':'PENDING','Final':'HOLD','WAN Time':rec.get('Time',''),
                          'Default Time':'','Notes':'', '_start':i,
                          '_reset_index':-1}
            continue
        cur=devices.get(key)
        if cur is None:continue
        if stage=='RESET_CONFIRM':
            cur['Reset']='YES' if result=='YES' else 'PENDING'
            cur['_reset_index']=i if result=='YES' else -1
            # A new reset attempt clears an earlier default verification.
            cur['Default']='PENDING';cur['Default Time']=''
        elif stage=='DEFAULT_VERIFY':
            if cur['_reset_index']>=0 and i>cur['_reset_index']:
                cur['Default']=result if result in {'PASS','FAIL','VERIFY_INCOMPLETE'} else 'VERIFY_INCOMPLETE'
                cur['Default Time']=rec.get('Time','')
            else:
                cur['Notes']='Default check without recorded Reset confirmation'
        cur['Final']='PASS' if (cur['WAN']=='OK' and cur['Reset']=='YES' and cur['Default']=='PASS') else 'HOLD'
    return [{k:v for k,v in d.items() if not k.startswith('_')} for d in devices.values()]

def batch_rows(folder):
    return rows_from_history(read_rows(folder,2))

def summary(folder,expected_count=None):
    rows=batch_rows(folder)
    count=len(rows)
    passed=sum(r['Final']=='PASS' for r in rows)
    incomplete=[r for r in rows if r['Final']!='PASS']
    enough=expected_count is not None and count==expected_count
    return {'rows':rows,'registered':count,'passed':passed,'pending':len(incomplete),
            'expected':expected_count,'complete':bool(enough and passed==expected_count),
            'unregistered':max(0,(expected_count or 0)-count)}

def record_reset(folder,mac,gpon,operator,router,mode):
    from batch_manager import is_closed
    if is_closed(folder):raise ValueError('Batch completed; record changes are blocked')
    if not any(r['MAC']==canonical_mac(mac) and r['GPON SN']==canonical_gpon(gpon) for r in batch_rows(folder)):
        raise ValueError('DUT not registered as WAN APPLY OK in the current batch.')
    add_history(folder,VERSION,mode,router,'RESET_CONFIRM','YES',canonical_mac(mac),canonical_gpon(gpon),'',operator,
                'Operator attests physical Reset action; settings must still pass Golden comparison')

