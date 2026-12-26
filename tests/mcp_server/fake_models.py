"""Stand-ins for the models. Run as a script, this is `mcp-server` with them plugged in."""

import hashlib
import re
import sys

from pydantic import BaseModel, JsonValue

from harness import ModelCache, RunSettings, Usage
from mcp_server.server import main
from mcp_server.wiring import Backends
from pipeline.config import Config
from pipeline.retrieve import build_retriever

DIMENSIONS = 64
PASSAGE_PATTERN = re.compile(r"\[Passage \d+\]\narticle id: (\S+)\n.*?text:\n([^\n]+)", re.DOTALL)


class FakeEmbedder:
    """Bag of words hashed into a small vector. It prints, to prove stdout is protected."""

    def embed(self, texts: list[str]) -> list[list[float]]:
        print("fake embedder: this must never reach the protocol stream", flush=True)
        return [self._vector(text) for text in texts]

    def _vector(self, text: str) -> list[float]:
        vector = [0.0] * DIMENSIONS
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            vector[int(hashlib.sha256(word.encode()).hexdigest(), 16) % DIMENSIONS] += 1.0
        return vector


class FakeChat:
    """Answers the check step with `verdict`, quoting the passages it was shown."""

    def __init__(self, verdict: str = "consistent", *, make_up_quotes: bool = False) -> None:
        self.verdict = verdict
        self.make_up_quotes = make_up_quotes
        self.calls = 0

    def complete(
        self, system: str, user: str, schema: type[BaseModel] | None = None
    ) -> tuple[JsonValue, Usage]:
        self.calls += 1
        first_by_article: dict[str, str] = {}
        for article_id, line in PASSAGE_PATTERN.findall(user):
            first_by_article.setdefault(article_id, line)
        wanted = {"consistent": 1, "conflict": 2, "no_coverage": 0}[self.verdict]
        claims: list[JsonValue] = [
            {
                "article_id": article_id,
                "quote": "This sentence is in no article." if self.make_up_quotes else line,
                "claim": "a claim",
            }
            for article_id, line in list(first_by_article.items())[:wanted]
        ]
        reply: dict[str, JsonValue] = {"verdict": self.verdict, "claims": claims}
        if self.verdict == "conflict":
            reply["conflict"] = {"kind": "numeric", "explanation": "They disagree."}
        return reply, Usage(input_tokens=100, output_tokens=20, cost_usd=0.001)


def fake_backends(config: Config, chat: FakeChat | None = None) -> Backends:
    cache = ModelCache(config.mcp.state / "cache")
    return Backends(
        retriever=build_retriever(config, cache, FakeEmbedder(), replay=False),
        chat=chat or FakeChat(),
        settings=RunSettings(config.mcp.state / "traces", cache, budget=config.run_budget),
    )


if __name__ == "__main__":
    sys.exit(main(backends=fake_backends))
