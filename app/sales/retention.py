"""Live provenance stays small; replaced state is preserved by transaction revision history."""
def source_references(value):
    found=set()
    if isinstance(value,dict):
        for key,child in value.items():
            if key=='source_id' and isinstance(child,str):found.add(child)
            elif key.endswith('source_ids') and isinstance(child,list):found.update(v for v in child if isinstance(v,str))
            if key!='sources':found.update(source_references(child))
    elif isinstance(value,list):
        for child in value:found.update(source_references(child))
    return found


def current_sources(old, updated, new_source):
    # The first source anchors immutable metadata (e.g. device family/offer branch).
    root=old['source_ids'][:1] if old else []
    referenced=source_references({k:v for k,v in updated.items() if k!='source_ids'})
    return list(dict.fromkeys(root+sorted(referenced)+[new_source]))


def retire_choices(workflow, changed):
    kinds={'facts':'fact','offers':'offer','policies':'policy','shipping':'shipping'}
    affected={(kinds[c['group']],c['id']) for c in changed if c['group'] in kinds}
    retired=[]
    for recommendation in workflow['recommendations']:
        refs=[ref for choice in recommendation['choices']+recommendation['rejected']
              for check in choice['checks'] for ref in check['refs']]
        if any((r['kind'],r['id']) in affected for r in refs):
            recommendation['choices']=[];recommendation['rejected']=[]
            message='Dữ liệu liên quan đã đổi. Lựa chọn trước được giữ trong lịch sử phiên bản; phân tích lại trước khi chọn hàng.'
            if message not in recommendation['warnings']:recommendation['warnings'].append(message)
            retired.append(recommendation['id'])
    return retired


def prune_sources(workflow):
    used=source_references(workflow)
    removed=[source['id'] for source in workflow['sources'] if source['id'] not in used]
    workflow['sources']=[source for source in workflow['sources'] if source['id'] in used]
    return removed
