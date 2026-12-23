"""화면 확인용 예시 자료. 실제 게시물이 아니다. 실행: python seed.py"""
from datetime import timedelta

import db


def after(days):
    return (db.today() + timedelta(days=days)).isoformat()


SAMPLES = [
    {"title": "터미널을 정리하는 도구 두 가지", "keywords": ["터미널", "개발"], "category": "정보", "links": ["https://example.com/tools"],
     "summary": "여러 작업을 한 창에서 나눠 보는 터미널과 에이전트용 브라우저를 소개합니다."},
    {"title": "평일 저녁 샐러드바 추가 할인", "place": "성수", "keywords": ["맛집", "할인"], "category": "혜택", "deadline": after(-3), "is_ad": True,
     "summary": "평일 저녁에만 적용되고 테이블 전원이 주문해야 합니다."},
    {"title": "성수 브런치 카페 두 곳", "place": "성수", "keywords": ["성수", "카페", "브런치"], "category": "맛집·카페",
     "summary": "성수역 근처 브런치 카페 두 곳을 소개합니다. 주말 오전에는 대기가 길어 평일이나 이른 시간을 추천합니다."},
    {"title": "대학생 AI 도구 12개월 무료", "category": "혜택", "deadline": after(8), "links": ["https://example.com/student"],
     "summary": "재학생 인증과 결제수단 등록이 필요합니다. 기간이 끝나기 전에 해지하지 않으면 자동 결제됩니다."},
    {"title": "겨울방학 데이터 분석 공모전", "keywords": ["공모전", "데이터"], "category": "대외활동", "deadline": after(1), "links": ["https://example.com/contest"],
     "summary": "3인 이하 팀으로 참가하고 기획서 5쪽을 제출합니다."},
    {"title": "디자인 스킬 8가지 정리", "category": "정보",
     "summary": "댓글을 남기면 자료를 보내 줍니다. 자료를 받으려면 이름과 이메일을 적어야 합니다."},
    {"title": "청년 문화패스 신청", "category": "혜택", "deadline": after(20), "links": ["https://example.com/pass"],
     "summary": "공연과 전시에 쓸 수 있는 포인트를 줍니다. 선착순이라 일찍 끝날 수 있습니다."},
]

if __name__ == "__main__":
    if db.list_items():
        raise SystemExit("이미 자료가 있어 넣지 않았습니다. 처음부터 하려면 data.db를 지우고 다시 실행하세요.")
    for sample in SAMPLES:
        db.add_item(sample)
    print(f"예시 자료 {len(SAMPLES)}개를 넣었습니다.")
