"""P9: the read-only API (plan 7.1): precomputed results, with a fixed OpenAPI file that the
dashboard is built against (src/frostline/serve/openapi.json).

- Every route is GET. Nothing is written, and no route scores a wallet that someone types in.
- /api/evidence/{wallet} answers only for a wallet Tether has frozen; any other address gets the
  same 404, so the answer says nothing about it (plan 10.1, rules 4 and 12). /api/evidence picks
  the wallet itself (the latest revealed trial entry, else the latest freeze in the registry), so
  scene 9 never sends an address.
- When the dashboard is built (dashboard/dist), the same app serves it, and with a live hub the
  live feed too, so the presentation runs on one port (plan 7.3.4, "Running it").
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from frostline.serve import results
from frostline.serve.results import Paths

OPENAPI_FILE = Path(__file__).with_name("openapi.json")


class Interval(BaseModel):
    mid: float
    lo: float | None
    hi: float | None


class LeadTimeRow(BaseModel):
    moment: str
    label: str
    model: Interval | None
    single: Interval | None
    checklist: Interval | None


class LeadTimes(BaseModel):
    ready: bool
    source: str | None
    data: list[LeadTimeRow] | None


class Count(BaseModel):
    right: Interval | None
    early: Interval | None
    wrong: Interval | None


class HonestCounts(BaseModel):
    ready: bool
    source: str | None
    data: dict[Literal["100", "500", "1000"], Count] | None


class Judged(Count):
    """Right, early and wrong per 1,000 judged warnings at one line, with 95% intervals, and the
    public votes caught, as the Test replay judges them (plan 6.9)."""

    warningsJudged: int | None  # warnings whose 30 days ended inside the days scored
    votes: int | None  # public votes judged
    caught: int | None  # warned in the 30 days before the vote
    caughtEarly: int | None  # warned at least 7 days before


class HeldOutData(BaseModel):
    first: str  # the held-out days, YYYY-MM-DD: 1 November 2026 to the day before the lock
    last: str
    days: int
    line: float  # the locked line
    censusUtc: str | None  # the registry copy the check judges with: no vote after it is known
    scoredUtc: str | None  # when the check scored the days: once, after the lock
    heldOut: Judged
    test: Judged | None  # the Test months at the same line, beside the held-out days
    openWarnings: float | None  # warnings still open at the census date, network-wide
    rightSoFar: float | None  # of them right so far
    pending: float | None  # of them pending: none is counted wrong


class HeldOut(BaseModel):
    ready: bool
    source: str | None
    data: HeldOutData | None


class SetRow(BaseModel):
    key: Literal["A", "B"]
    name: str
    auroc: Interval | None


class Sets(BaseModel):
    ready: bool
    source: str | None
    data: list[SetRow] | None


class Grid(BaseModel):
    types: list[str]
    grid: list[list[float | None]]


class TypeGrid(BaseModel):
    ready: bool
    source: str | None
    data: Grid | None


class StarPoint(BaseModel):
    id: str
    type: str | None
    x: float
    y: float


class StarMap(BaseModel):
    ready: bool
    source: str | None
    data: list[StarPoint] | None


class FramingData(BaseModel):
    framed: dict[str, list[float | None]]
    medianCost: dict[str, float | None]
    meter: dict[str, list[float]] | None  # median score after 0 to 8 planted payments, per version
    lines: dict[str, float] | None  # each version's own line, at the kept model's workload


class Framing(BaseModel):
    ready: bool
    source: str | None
    data: FramingData | None


class CheckResult(BaseModel):
    n: int
    name: str
    passed: bool | None


class VerdictData(BaseModel):
    checks: list[CheckResult]
    sentence: str | None
    failed: list[str]
    note: str | None


class Verdict(BaseModel):
    ready: bool
    source: str | None
    data: VerdictData | None


class ReplayPoint(BaseModel):
    id: str
    later: bool  # a frozen wallet, or one of its anonymous Set B wallets
    x: float
    path: list[float | None]  # the score on each day before the vote, nearest first


class ReplayData(BaseModel):
    line: float
    days: int
    points: list[ReplayPoint]


class Replay(BaseModel):
    ready: bool
    source: str | None
    data: ReplayData | None


class TrialList(BaseModel):
    listDate: str
    cutoff: str
    sealUtc: str | None
    root: str
    bitcoinBlock: int | None
    size: int
    daysElapsed: float | None
    hitsSoFar: int | None
    earlyHitsSoFar: int | None


class Funnel(BaseModel):
    active: int | None
    screened: int | None
    scored: int | None
    aboveLine: int | None


class Reveal(BaseModel):
    wallet: str
    listDate: str
    root: str
    frozenUtc: str | None = None


class Trial(BaseModel):
    kind: Literal["trial", "demonstration", "verdict pending"]
    label: Literal["so far", "final"]
    lists: list[TrialList]
    daysWithoutList: list[str]  # YYYY-MM-DD: over, and no root sealed (plan 6.9)
    funnel: Funnel | None
    reveals: list[Reveal]


class Lock(BaseModel):
    recorded: bool
    sha256: str | None


class KeptModel(BaseModel):
    name: str
    sha256: str


class DataCheck(BaseModel):
    name: str
    passed: bool
    failed: list[str]


class QueryRun(BaseModel):
    utc: str | None
    purpose: str | None
    bytesBilled: int | None


class Calls(BaseModel):
    used: int
    cap: int


class Health(BaseModel):
    lock: Lock
    keptModel: KeptModel | None
    dataChecks: list[DataCheck]
    lastBigQueryRun: QueryRun | None
    tronGridCallsToday: Calls | None


class EvidenceNode(BaseModel):
    id: str
    role: Literal["centre", "frozen", "exchange", "counterparty"]
    label: str
    frozenDay: float | None
    x: float
    y: float


class EvidenceEdge(BaseModel):
    id: str
    source: str
    target: str
    firstDay: float


class Evidence(BaseModel):
    nodes: list[EvidenceNode]
    edges: list[EvidenceEdge]
    start: float  # the first day shown, in days from the vote (negative)


class Note(BaseModel):
    """A note by the AI helpers on a wallet Tether froze, approved by a person (plan 3.8)."""

    text: str
    asOf: str
    model: str
    source: Literal["model", "template"]


class LatestEvidence(Evidence):
    wallet: str  # frozen by Tether: the only kind of address an answer may hold
    note: Note | None = None


class EvidenceAnswer(BaseModel):
    ready: bool
    source: str | None
    data: LatestEvidence | None


RESULT_MODELS = {
    "lead-times": LeadTimes,
    "replay": Replay,
    "honest-counts": HonestCounts,
    "sets": Sets,
    "type-grid": TypeGrid,
    "star-map": StarMap,
    "framing": Framing,
    "verdict": Verdict,
    "held-out": HeldOut,
}


def create_api(paths: Paths | None = None, live_router=None) -> FastAPI:
    paths = paths or Paths()
    app = FastAPI(
        title="FrostLine read-only API",
        version="1",
        description="Precomputed results for the dashboard (plan 7.1). Read-only.",
        docs_url=None,
        redoc_url=None,
    )

    def add_result(name: str, model: type[BaseModel]) -> None:
        def get() -> dict:
            return results.RESULTS[name](paths)

        get.__name__ = "results_" + name.replace("-", "_")
        app.get(f"/api/results/{name}", response_model=model, operation_id=get.__name__)(get)

    for name, model in RESULT_MODELS.items():
        add_result(name, model)

    @app.get("/api/trial", response_model=Trial, operation_id="trial")
    def trial() -> dict:
        return results.trial(paths)

    @app.get("/api/health", response_model=Health, operation_id="health")
    def health() -> dict:
        return results.health(paths)

    @app.get("/api/evidence", response_model=EvidenceAnswer, operation_id="evidence_latest")
    def evidence_latest() -> dict:
        return results.evidence_latest(paths)

    @app.get(
        "/api/evidence/{wallet}",
        response_model=Evidence,
        operation_id="evidence",
        responses={404: {"description": "Shown for wallets Tether has frozen only"}},
    )
    def evidence(wallet: str) -> dict:
        graph = results.evidence(wallet, paths)
        if graph is None:
            raise HTTPException(404, "evidence is shown for wallets Tether has frozen only")
        return graph

    if live_router is not None:
        app.include_router(live_router)

    if (paths.dist / "index.html").is_file():

        @app.get("/{path:path}", include_in_schema=False)
        def dashboard(path: str) -> FileResponse:
            if path.startswith(("api/", "live/")):
                raise HTTPException(404)
            target = (paths.dist / path).resolve()
            inside = paths.dist.resolve() in target.parents
            if path and inside and target.is_file():
                return FileResponse(target)
            return FileResponse(paths.dist / "index.html")

    return app


def openapi_text(app: FastAPI | None = None) -> str:
    import json

    spec = (app or create_api(Paths(dist=Path("/nonexistent")))).openapi()
    return json.dumps(spec, indent=1, sort_keys=True) + "\n"
