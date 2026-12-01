"""Guided quote demo INPUTS only. No labels, expected totals or canned results."""
from hashlib import sha256
from pathlib import Path
from app.sales.data_adapter import starter_bundle


INTRO='Mình cần cả sạc và cáp cho thiết bị mẫu C, tối đa 350k cả ship, giao vùng A.'


def bundle():
    data=starter_bundle();sid='quote_demo_catalog_scope'
    data['sources'].append({'id':sid,'origin':'synthetic','locator':'app/sales/quote_demo.py: guided catalog scope',
        'sha256':sha256(Path(__file__).read_bytes()).hexdigest(),'observed_at':None})
    # The odd-price rounding SKU remains in starter/evaluation; this guided shop
    # deliberately stops offering it so ordinary charger/cable pairs are visible.
    offer=next(o for o in data['offers'] if o['product_id']=='cable_fraction')
    offer['active']=False;offer['version']+=1;offer['source_ids'].append(sid)
    return data
