"""Finite graphs and live adapters share reset(seed), observe() and act(action_id)."""

import random
import math
from collections import Counter, deque
from copy import deepcopy
from .judge import scores, encode, fingerprint

PROFILES = {
    "novice": "Prefer the obvious, simple path",
    "explorer": "Find optional information and explore",
    "careful": "Verify before committing; preserve resources",
    "speed": "Finish in few actions",
}


class Graph:
    def __init__(self, data):
        self.nodes = data["nodes"]
        self.start = data["start"]
        if self.start not in self.nodes:
            raise ValueError("The start field must name a node in the graph.")
        for key, node in self.nodes.items():
            if node.get("end") and node.get("actions"):
                raise ValueError(
                    "Remove the actions from the ending node or remove its end field."
                )
            for name, action in node.get("actions", {}).items():
                if not name or action["to"] not in self.nodes:
                    raise ValueError((key, name))

    def reset(self, seed):
        self.key = self.start

    def observe(self):
        node = self.nodes[self.key]
        return dict(
            state=self.key,
            end=node.get("end"),
            text=node.get("text", ""),
            actions={k: v["label"] for k, v in node.get("actions", {}).items()},
        )

    def act(self, key):
        self.key = self.nodes[self.key]["actions"][key]["to"]


def audit(data):
    """Find the shortest route to each fault, tracking what the player knows and owes."""
    game = Graph(data)
    todo = deque([(game.start, frozenset(), frozenset(), [])])
    seen = set()
    reached = set()
    errors = {}

    def add(code, subject):
        errors.setdefault(
            (key, code, subject), dict(state=key, rule=code, detail=subject, path=path)
        )

    while todo:
        key, facts, debts, path = todo.popleft()
        signature = (key, facts, debts)
        if signature in seen:
            continue
        seen.add(signature)
        if len(seen) > 20000:
            raise ValueError(
                "Search reached 20,000 distinct histories. Split the graph into smaller scenes."
            )
        reached.add(key)
        node = game.nodes[key]
        actions = node.get("actions", {})
        for f in set(node.get("requires", [])) - facts:
            add("unknown-fact", f)
        facts = (facts - set(node.get("forget", []))) | set(node.get("learn", []))
        for f in facts:
            if not f.startswith("!") and "!" + f in facts:
                add("contradiction", f)
        debts = (debts | set(node.get("promise", []))) - set(node.get("fulfil", []))
        if node.get("end"):
            for d in debts:
                add("broken-promise", d)
        elif not actions:
            add("dead-end", key)
        destinations = {}
        for name, a in actions.items():
            target = a["to"]
            if target in destinations:
                add("same-destination", destinations[target] + " / " + name)
            destinations[target] = name
            todo.append((target, facts, debts, path + [name]))
    for key in sorted(set(game.nodes) - reached):
        path = None
        add("unreachable-ending" if game.nodes[key].get("end") else "unreachable", key)
    return sorted(errors.values(), key=lambda x: (x["state"], x["rule"], x["detail"]))


def snapshot(game):
    obs = deepcopy(game.observe())
    encode(obs)
    if not isinstance(obs.get("state"), str) or not obs["state"]:
        raise ValueError("Return a nonempty string in the state field.")
    if not isinstance(obs.get("actions"), dict) or any(
        not isinstance(k, str) or not k or not isinstance(v, str)
        for k, v in obs["actions"].items()
    ):
        raise ValueError("Map each nonempty action ID to a text label.")
    if obs.get("end") and obs["actions"]:
        raise ValueError("An ending must return an empty actions object.")
    return obs


def play(factory, profiles=PROFILES, seeds=(0,), limit=12, policy="first", judge=None):
    if limit < 1 or policy not in ("first", "random", "judge"):
        raise ValueError("Use a positive move limit and select first, random or judge.")
    runs = []
    for seed in seeds:
        for name, goal in profiles.items():
            game = factory()
            game.reset(seed)
            trace = dict(
                player=name,
                goal=goal,
                seed=seed,
                policy=policy,
                steps=[],
                states=[snapshot(game)],
            )
            runs.append((game, random.Random(seed), trace))
    if not runs:
        raise ValueError("No players")
    for turn in range(limit):
        active = []
        prompts = []
        for game, rng, t in runs:
            obs = t["states"][-1]
            if obs.get("end") or not obs["actions"]:
                continue
            actions = list(obs["actions"])
            active.append((game, rng, t, actions))
            if policy == "judge":
                data = dict(
                    goal=t["goal"],
                    scene=obs.get("text", ""),
                    options=obs["actions"],
                    recent=[s["action"] for s in t["steps"][-4:]],
                )
                prompts.extend(
                    "Is this the best legal move for this player? "
                    + encode(dict(data, candidate=k)).decode()
                    for k in actions
                )
        if not active:
            break
        values = iter(scores(prompts, judge)) if prompts else None
        for game, rng, t, actions in active:
            probs = {k: next(values) for k in actions} if values else {}
            chosen = (
                max(actions, key=probs.get)
                if probs
                else (rng.choice(actions) if policy == "random" else actions[0])
            )
            game.act(chosen)
            t["steps"].append(dict(action=chosen, scores=probs))
            t["states"].append(snapshot(game))
    for _, _, t in runs:
        last = t["states"][-1]
        t["outcome"] = last.get("end") or ("limit" if last["actions"] else "dead-end")
    return [t for _, _, t in runs]


def replay(factory, trace):
    game = factory()
    game.reset(trace["seed"])
    if len(trace["steps"]) + 1 != len(trace["states"]):
        raise ValueError("Truncated replay")
    for i, expected in enumerate(trace["states"]):
        actual = snapshot(game)
        if encode(actual) != encode(expected):
            raise AssertionError(
                dict(
                    turn=i,
                    path=[s["action"] for s in trace["steps"][:i]],
                    expected=expected,
                    actual=actual,
                )
            )
        if i < len(trace["steps"]):
            key = trace["steps"][i]["action"]
            if key not in actual["actions"]:
                raise ValueError("Illegal action")
            game.act(key)
    last = trace["states"][-1]
    if trace["outcome"] != (
        last.get("end") or ("limit" if last["actions"] else "dead-end")
    ):
        raise AssertionError("Outcome mismatch")
    return True


def metrics(traces):
    if not traces:
        raise ValueError("No traces")
    n = len(traces)
    paths = Counter(tuple(s["action"] for s in t["steps"]) for t in traces)
    wins = [len(t["steps"]) for t in traces if t["outcome"] == "win"]
    return dict(
        runs=n,
        states=len({s["state"] for t in traces for s in t["states"]}),
        distinct_paths=len(paths),
        path_entropy_bits=-sum((k / n) * math.log2(k / n) for k in paths.values()),
        outcomes=dict(Counter(t["outcome"] for t in traces)),
        success_rate=len(wins) / n,
        moves_per_win=sum(wins) / len(wins) if wins else None,
    )


def regression(trace):
    """Generate a unittest that exercises the current adapter rather than a frozen copy."""
    return (
        "import json, unittest\nfrom adapter import factory\nfrom rorubin.play import replay\n\n"
        "class ReplayTest(unittest.TestCase):\n    def test_observed_path(self):\n"
        f"        replay(factory, json.loads({encode(trace).decode()!r}))\n"
    )


def accessible(elements):
    issues = []
    for i, e in enumerate(elements):

        def flag(rule):
            issues.append(dict(element=i, rule=rule))

        if not e.get("name", "").strip():
            flag("missing-name")
        if e.get("interactive") and e.get("keyboard") is not True:
            flag("keyboard-unverified")
        if e.get("clipped"):
            flag("clipped")
        if "fg" in e and "bg" in e:

            def luminance(c):
                if len(c) != 3 or any(
                    type(v) is not int or not 0 <= v <= 255 for v in c
                ):
                    raise ValueError("Expected RGB bytes")
                return sum(
                    w * (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
                    for v, w in zip((x / 255 for x in c), (0.2126, 0.7152, 0.0722))
                )

            hi, lo = sorted([luminance(e["fg"]), luminance(e["bg"])], reverse=True)
            if (hi + 0.05) / (lo + 0.05) < (3 if e.get("large") else 4.5):
                flag("contrast")
    return issues


def compare(a, b):
    """Compare aligned grayscale frames and semantic states by action path."""
    if [x["action"] for x in a["steps"]] != [x["action"] for x in b["steps"]] or a[
        "seed"
    ] != b["seed"]:
        raise ValueError("Unmatched paths")
    if len(a["states"]) != len(b["states"]) or len(a["states"]) != len(a["steps"]) + 1:
        raise ValueError("Mismatched frame counts")
    diffs = []
    for i, (x, y) in enumerate(zip(a["states"], b["states"])):
        x, y = x.copy(), y.copy()
        left, right = x.pop("frame", None), y.pop("frame", None)
        if left is not None or right is not None:
            if not left or not right or len(left) != len(right) or not left[0]:
                raise ValueError("Frame size")
            values = []
            for row, col in zip(left, right):
                if len(row) != len(col) or len(row) != len(left[0]):
                    raise ValueError("Ragged frame")
                if any(type(v) is not int or not 0 <= v <= 255 for v in row + col):
                    raise ValueError("Invalid pixel")
                values.extend(abs(v - w) for v, w in zip(row, col))
            if max(values):
                diffs.append(
                    dict(
                        turn=i,
                        mean_absolute_error=sum(values) / len(values),
                        changed_pixels=sum(v > 0 for v in values),
                    )
                )
        if fingerprint(x) != fingerprint(y):
            diffs.append(
                dict(
                    turn=i,
                    changed_fields=sorted(
                        k
                        for k in x.keys() | y.keys()
                        if k not in x or k not in y or encode(x[k]) != encode(y[k])
                    ),
                )
            )
    return diffs
