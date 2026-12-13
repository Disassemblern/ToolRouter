from typing import Literal

from toolrouter.shared.ranking import Classifier

def create_classifier(name: Literal["jev", "keyword"]) -> Classifier: ...
