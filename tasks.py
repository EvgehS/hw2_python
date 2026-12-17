from itertools import pairwise
from math import dist
from random import shuffle
from time import perf_counter

from pydantic import BaseModel, Field

from database import DATA, Result, Run, Session


class TestParams(BaseModel, extra="forbid"):
    seconds: int = Field(ge=1)


class TestResult(BaseModel):
    iterations: int


def test(seconds: int) -> TestResult:
    end = perf_counter() + seconds
    count = 0
    while perf_counter() < end:
        count += 1
    return TestResult(iterations=count)


class RouteParams(BaseModel, extra="forbid"):
    seconds: int = Field(default=5, ge=5)
    points: list[tuple[int, int]] = Field(
        default=[
            (2, 5), (9, 3), (1, 8), (6, 2), (4, 9),
            (8, 7), (3, 1), (7, 5), (5, 6), (1, 3),
        ],
        min_length=2,
    )


class RouteResult(BaseModel):
    route: list[tuple[int, int]]
    distance: float


def route_length(route):
    return sum(dist(a, b) for a, b in pairwise(route))


def find_route(seconds: int, points: list) -> RouteResult:
    depot = (0, 0)
    order = points.copy()
    best = [depot, *order, depot]
    shortest = route_length(best)
    end = perf_counter() + seconds
    while perf_counter() < end:
        shuffle(order)
        route = [depot, *order, depot]
        distance = route_length(route)
        if distance < shortest:
            best = route
            shortest = distance
    return RouteResult(route=best, distance=round(shortest, 2))


TASKS = {
    "test": (TestParams, test, TestResult),
    "route": (RouteParams, find_route, RouteResult),
}


def execute(run_id: int):
    with Session() as db:
        run = db.get(Run, run_id)
        run.status = "running"
        db.commit()
        try:
            _, solve, _ = TASKS[run.task]
            result = solve(**run.params)
            path = DATA / f"{run_id}.json"
            path.write_text(result.model_dump_json(), encoding="utf-8")
            data = result.model_dump()
            db.add(Result(run_id=run_id, data=data, file=str(path)))
            run.status = "done"
        except Exception as error:
            run.status = "error"
            run.error = str(error)
        db.commit()
