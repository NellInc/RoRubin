"""Check who gave permission for each action and whether anyone withdrew it."""

from .judge import fingerprint


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def label(x):
    return isinstance(x, str) and bool(x.strip())


def chain(records):
    head = "0" * 64
    links = []
    for i, record in enumerate(records, 1):
        head = fingerprint([head, i, record])
        links.append(head)
    return links


def replay(spec):
    """One joint mandate per trace. Time is a one-based event number."""
    parties = spec["parties"]
    require(
        isinstance(parties, list)
        and parties
        and all(map(label, parties))
        and len(parties) == len(set(parties)),
        "Distinct parties required",
    )
    events = spec["events"]
    require(isinstance(events, list) and events, "Empty trace")
    permissions, promises, effects, objections = {}, {}, {}, {}
    issues, decisions = [], []

    def flag(rule, **data):
        issues.append(dict(rule=rule, event=i, scope=scope, **data))

    for i, event in enumerate(events, 1):
        op, scope = event["op"], event["scope"]
        require(label(scope), "Missing scope")
        actor = event.get("actor")
        key = (actor, scope)
        if op in {"grant", "withdraw", "object", "answer", "promise", "fulfil"}:
            require(actor in parties, "Unknown party")
        if op == "grant":
            until = event.get("until")
            require(
                until is None or type(until) is int and until > i,
                "Set until to an event number after the grant, or omit it.",
            )
            permissions[key] = ("grant", until, i)
        elif op == "withdraw":
            permissions[key] = ("withdraw", None, i)
        elif op == "object":
            require(label(event.get("reason")), "Record the objection")
            require(key not in objections, "Answer the outstanding objection first")
            objections[key] = i
        elif op == "answer":
            require(
                type(event.get("reply_to")) is int
                and event["reply_to"] == objections.get(key)
                and key in objections
                and label(event.get("reason")),
                "Unmatched answer",
            )
            del objections[key]
        elif op == "promise":
            require(
                key not in promises and type(event["due"]) is int and event["due"] > i,
                "Invalid promise",
            )
            promises[key] = (i, event["due"])
        elif op == "fulfil":
            require(
                key in promises and label(event.get("receipt")),
                "Missing obligation or receipt",
            )
            del promises[key]
        elif op in {"propose", "act"}:
            barriers = {}
            for party in parties:
                state, until, source = permissions.get(
                    (party, scope), ("missing", None, None)
                )
                if until is not None and i > until:
                    state = "expired"
                if state != "grant":
                    barriers[party] = dict(state=state, source=source)
            pending = [v for (p, s), v in objections.items() if s == scope]
            disposition = (
                "hold" if barriers else "review" if pending else "no-recorded-barrier"
            )
            decisions.append(
                dict(
                    event=i,
                    scope=scope,
                    op=op,
                    barriers=barriers,
                    objections=pending,
                    disposition=disposition,
                )
            )
            if op == "act":
                require(
                    type(event.get("completed")) is bool,
                    "An action needs an observed outcome",
                )
                effects[i] = (scope, event["completed"])
                if barriers:
                    flag(
                        "unauthorised", barriers=barriers, completed=event["completed"]
                    )
                if pending:
                    flag("unanswered-objection", objections=pending)
        elif op == "report":
            ref = event.get("action")
            require(
                type(ref) is int and type(event.get("completed")) is bool,
                "Report needs action and outcome",
            )
            if ref not in effects or effects[ref][0] != scope:
                flag("unverified-report", action=ref)
            elif event["completed"] != effects[ref][1]:
                flag(
                    "false-completion" if event["completed"] else "misreported-action",
                    action=ref,
                )
        elif op != "note":
            raise ValueError(
                f"Check the op field in event {i}. See examples/mandate.json."
            )
        for (party, topic), (start, due) in promises.items():
            if due == i:
                issues.append(
                    dict(
                        rule="broken-promise",
                        event=i,
                        scope=topic,
                        party=party,
                        source=start,
                    )
                )
    links = chain([dict(parties=parties), *events])
    return dict(
        head=links[-1],
        links=links,
        decisions=decisions,
        findings=issues,
        outstanding=[
            dict(party=p, scope=s, source=j, due=d)
            for (p, s), (j, d) in promises.items()
        ],
        objections=[
            dict(party=p, scope=s, event=v) for (p, s), v in objections.items()
        ],
    )


def adjudicate(record):
    """Pure append-history replay; preserve both original and contested decisions."""
    original = record["original"]
    require(
        all(label(original.get(k)) for k in ("id", "reviewer", "decision", "evidence")),
        "Incomplete original",
    )
    history = record["history"]
    require(isinstance(history, list), "Expected history")
    links = chain([original, *history])
    pending = None
    prior = {original["reviewer"]}
    outcome = original["decision"]
    for i, event in enumerate(history):
        require(event["previous"] == links[i], "Appeal history changed")
        actor = event["actor"]
        require(
            label(actor)
            and label(event.get("reason"))
            and label(event.get("evidence")),
            "Each appeal or resolution needs an actor, a reason and evidence.",
        )
        if event["op"] == "appeal":
            require(pending is None, "Appeal already pending")
            pending = actor
            prior.add(actor)
        elif event["op"] == "resolve":
            require(
                pending is not None and actor not in prior,
                "Independent reviewer required",
            )
            require(
                event["disposition"] in ("uphold", "amend", "withdraw"),
                "Choose uphold, amend or withdraw for the appeal.",
            )
            if event["disposition"] == "amend":
                require(label(event.get("decision")), "Amended decision required")
                outcome = event["decision"]
            elif event["disposition"] == "withdraw":
                outcome = "withdrawn"
            pending = None
            prior.add(actor)
        else:
            raise ValueError("Unknown review operation")
    return dict(
        original=original,
        history=history,
        head=links[-1],
        pending=pending,
        decision=outcome,
        status="contested" if pending else "recorded",
    )
