"""Venus guide and model checks. Preserve original measurements and custom settings."""

PRIORITIES = """## 비너스 여성 속옷 보정 우선순위

피부 음영, 제품 밖으로 튀어나온 살, 몸매 라인, 실오라기 제거, 자연스러운 곡선을 사진마다 확인합니다. 착용감과 소재를 먼저 확인하고 보이는 문제에만 작업합니다.

1. 피부 음영은 배꼽·척추·팔과 몸의 접촉 그늘을 유지하고 접힌 선과 좁은 굴곡만 완화합니다. 광원 방향과 피부색을 맞추고 경계, 번짐과 붓 자국을 확인합니다.
2. 컵 옆과 겨드랑이, 등 밴드, 하의 위아래에서 튀어나온 살은 실제 외곽과 눌린 자국을 분리합니다. 원단을 고정하고 돌출된 피부를 안쪽으로 연결합니다.
3. 몸매 라인은 양팔과 허리, 골반과 허벅지를 독립적으로 봅니다. 옆으로 누웠을 때와 앉았을 때는 체중이 실린 부분을 억지로 키우거나 눌러 펴지 않습니다.
4. 실오라기는 확대해 끊어지거나 밖으로 튀어나온 실 끝과 먼지만 제거합니다. 레이스 잔결, 자수, 망사, 고리, 끈, 봉제선은 보호합니다. 구분할 수 없거나 도구로 처리하지 못한 부분은 위치와 이유를 적어 재검으로 남깁니다.
5. 자연스러운 곡선은 펜 표시를 숨기고 어깨부터 팔꿈치, 컵 아래부터 하의와 다리까지 길게 확인합니다. 두 봉우리, 국소 패임, 경계 꺾임과 주변 소품 왜곡이 남았는지 전후를 비교합니다."""

# Upgrade older workspaces at read time. Never write over custom guides.
def guide(text):
    text=text.replace('루이엔젤의 팔 윤곽 정리 방식을 따릅니다. ', '').replace('루이엔젤의 배경 보호 원칙을 적용합니다. ', '')
    text=text.replace('소품, 베일과 의상 디테일','소품, 거울과 제품 디테일')
    if PRIORITIES not in text:
        text=PRIORITIES+'\n\n'+text
    if '12월 20일에는 1217' not in text:
        text+='\n과거 재검에서 복부 약 75%, 골반 약 55%는 당시 과한 시안 대비 조정 기록입니다. 새 사진에 비율을 고정하지 마세요. 앉은 힙은 키우지 말고, 등 눌림과 골반 옆선은 분리하세요. 복부 음영과 옆구리의 경계가 끊기지 않게 하세요.'
    return text

FIELDS={'shading':'피부 음영','overhang':'튀어나온 살','body':'몸매 라인','threads':'실오라기','curves':'자연스러운 곡선'}
REVIEW='\n다섯 항목을 모두 확인하세요. '+', '.join(k+'은 '+v for k,v in FIELDS.items())+'. 미흡한 항목의 위치와 원인은 reason에 적으세요. 보이지 않는 부분은 해당 없음, 확인 불가 또는 실오라기 제거 도구가 필요한 위치가 남으면 재검으로 기록하세요. 실제 실행이 확인되지 않은 처리를 완료로 표시하지 마세요.'

def check(verdict):
    issues=[label for key,label in FIELDS.items() if verdict[key]=='재검']
    if issues:
        msg='재검 필요 · '+', '.join(issues)
        verdict['alerts'].append(msg)
        if verdict['verdict']=='승인':
            verdict['verdict']='보류' if verdict['threads']=='재검' else '재작업'
        verdict['reason']=msg+' · '+verdict['reason']
    return verdict
