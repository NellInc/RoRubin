"""Connect a scoring service or exchange requests and answers as files."""

from dataclasses import dataclass
import json
from typing import Callable
from .judge import encode, fingerprint, number, cached


class GeminiFiles:
    """Native file shape for the existing digest-reviewed Vertex sender."""

    name = "vertex:gemini-decision-2"

    def __init__(self, directory):
        self.answer = cached(directory)

    def __call__(self, batch):
        return self.answer(batch)


@dataclass(frozen=True)
class DecisionAPI:
    """Pass an SDK or HTTP adapter returning {question_id: yes_score} as decide."""

    name: str
    decide: Callable
    max_questions: int = 1000
    max_bytes: int = 198000

    def __post_init__(self):
        if (
            not isinstance(self.name, str)
            or not self.name.strip()
            or not callable(self.decide)
        ):
            raise ValueError(
                "A provider/version name and decision function are required"
            )
        for limit in (self.max_questions, self.max_bytes):
            if type(limit) is not int or limit <= 0:
                raise ValueError(
                    "Set max_questions and max_bytes to positive integers."
                )

    def __call__(self, batch):
        ids = set(batch["questions"])
        scores = self.decide(batch)
        if not isinstance(scores, dict) or set(scores) != ids:
            raise ValueError("Expected one score per question ID")
        results = {}
        for key, score in scores.items():
            if type(score) is bool:
                score = int(score)
            if not number(score) or not 0 <= score <= 1:
                raise ValueError("Expected a boolean or a finite yes score from 0 to 1")
            results[key] = {"noul": score}
        return results


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate response key")
    return result


def exchange(directory, name, **limits):
    """File bridge for any language. Review the request before choosing a transport."""

    def decide(batch):
        digest = fingerprint(batch)
        path = directory / (digest + ".request")
        answer = path.with_suffix(".answer")
        directory.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            with path.open("xb") as out:
                out.write(encode(batch))
        if path.read_bytes() != encode(batch):
            raise ValueError("Request changed")
        if not answer.exists():
            raise FileNotFoundError(f"Review and score {path}")
        data = json.loads(answer.read_text(encoding="utf-8"), object_pairs_hook=_unique)
        if not isinstance(data, dict) or data.get("sha256") != digest:
            raise ValueError("Answer does not identify this request")
        return data.get("scores")

    return DecisionAPI(name, decide, **limits)
