"""Offline keyword-search demo against fictional project cards."""

import argparse

from app.content import Chunk
from app.retrieval import InMemoryRetriever

SAMPLES = (
    Chunk(
        "garden",
        "온실 기록장",
        "sample:greenhouse",
        "가상 프로젝트",
        "온실 기록장은 온실의 습도와 온도를 기록해 주간 표로 보여 주는 가상 프로젝트예요.",
    ),
    Chunk(
        "bus",
        "별빛 버스 지도",
        "sample:bus-map",
        "가상 프로젝트",
        "별빛 버스 지도는 야간 버스 노선과 환승 위치를 보여 주는 가상 프로젝트예요.",
    ),
)


def demo_answer(question: str) -> str:
    label = "[가상 자료 데모 · 키워드 검색 · AI 생성 아님]"
    retriever = InMemoryRetriever()
    retriever.replace(list(SAMPLES))
    results = retriever.search(question, limit=1)
    if not results:
        return f"{label}\n가상 자료에서 관련 근거를 찾지 못했어요."
    source = results[0].chunk
    return f"{label}\n{source.text}\n근거: {source.title} ({source.url})"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question", help="가상 프로젝트에 대한 질문")
    args = parser.parse_args()
    print(demo_answer(args.question))


if __name__ == "__main__":
    main()
