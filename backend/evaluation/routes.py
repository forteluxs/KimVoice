from fastapi import APIRouter
from .contracts import CASES, VERSION, Experiment


def routes(queue,get):
    api = APIRouter(prefix="/evaluation")

    @api.get("")
    def dataset():
        return dict(version=VERSION,cases=CASES)

    @api.post("",status_code=202)
    def evaluate(request: Experiment):
        for item in request.candidates:
            if item.source:
                get("asset",item.source)
        if request.reference:
            get("asset",request.reference)
        return queue.submit("evaluation",request.text[:70],request.model_dump())
    return api
