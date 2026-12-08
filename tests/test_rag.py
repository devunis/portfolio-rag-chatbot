import asyncio
from types import SimpleNamespace

from app.config import Settings
from app.rag import RagService


class FakeLoader:
    async def load(self):
        return [
            {
                "id": "career",
                "title": "백엔드 실무 경력",
                "url": "/about/",
                "type": "경력",
                "answer": "푸른소나무에서 백엔드 개발자로 근무했습니다.",
            }
        ]


class FakeEmbeddings:
    async def create(self, **kwargs):
        return SimpleNamespace(
            data=[SimpleNamespace(embedding=[1.0, 0.0]) for _ in kwargs["input"]]
        )


class FakeResponses:
    async def create(self, **_kwargs):
        return SimpleNamespace(output_text="허정윤은 푸른소나무에서 백엔드 개발자로 근무했습니다.")


class FakeOpenAI:
    def __init__(self):
        self.embeddings = FakeEmbeddings()
        self.responses = FakeResponses()


def test_rag_answer_contains_sources() -> None:
    settings = Settings(openai_api_key="test", index_on_startup=False)
    service = RagService(settings, loader=FakeLoader(), client=FakeOpenAI())
    response = asyncio.run(service.ask("어느 회사에서 일했나요?"))
    assert response.mode == "rag"
    assert "푸른소나무" in response.answer
    assert response.sources[0].url == "/about/"


def test_concurrent_first_questions_build_index_once() -> None:
    class CountingLoader(FakeLoader):
        calls = 0

        async def load(self):
            self.calls += 1
            await asyncio.sleep(0)
            return await super().load()

    class CountingEmbeddings(FakeEmbeddings):
        indexing_calls = 0

        async def create(self, **kwargs):
            if any("푸른소나무" in text for text in kwargs["input"]):
                self.indexing_calls += 1
            return await super().create(**kwargs)

    async def scenario() -> None:
        settings = Settings(index_on_startup=False, openai_api_key=None)
        loader = CountingLoader()
        client = FakeOpenAI()
        client.embeddings = CountingEmbeddings()
        service = RagService(settings, loader=loader, client=client)

        answers = await asyncio.gather(*[service.ask("어느 회사에서 일했나요?") for _ in range(8)])
        assert all(answer.sources[0].url == "/about/" for answer in answers)
        assert loader.calls == client.embeddings.indexing_calls == 1

        await service.reindex()
        assert loader.calls == client.embeddings.indexing_calls == 2

    asyncio.run(scenario())
