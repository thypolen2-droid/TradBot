import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path

from tradbot.ai.features import FEATURE_COLUMNS, FeatureRow, feature_vector


@dataclass(frozen=True)
class ValidationMetrics:
    samples: int
    train_samples: int
    validation_samples: int
    accuracy: float
    precision: float
    recall: float
    positive_rate: float


@dataclass(frozen=True)
class Prediction:
    probability_up: float
    confidence: float
    recommendation: str


class BaselineLogisticModel:
    def __init__(self, weights: list[float] | None = None, bias: float = 0.0) -> None:
        self.weights = weights or [0.0] * len(FEATURE_COLUMNS)
        self.bias = bias

    def train(self, rows: list[FeatureRow], epochs: int = 300, learning_rate: float = 0.1) -> None:
        if not rows:
            raise ValueError("Cannot train model without feature rows")

        for _ in range(epochs):
            for row in rows:
                target = float(row.target or 0)
                features = feature_vector(row)
                probability = self.predict_probability(features)
                error = probability - target
                for index, value in enumerate(features):
                    self.weights[index] -= learning_rate * error * value
                self.bias -= learning_rate * error

    def predict_row(self, row: FeatureRow) -> Prediction:
        probability = self.predict_probability(feature_vector(row))
        confidence = abs(probability - 0.5) * 2
        recommendation = "BUY" if probability >= 0.6 else "AVOID" if probability <= 0.4 else "HOLD"
        return Prediction(
            probability_up=round(probability, 6),
            confidence=round(confidence, 6),
            recommendation=recommendation,
        )

    def predict_probability(self, features: list[float]) -> float:
        score = self.bias + sum(weight * value for weight, value in zip(self.weights, features, strict=True))
        return 1 / (1 + math.exp(-max(min(score, 50), -50)))

    def to_dict(self) -> dict[str, object]:
        return {"type": "baseline_logistic", "feature_columns": FEATURE_COLUMNS, "weights": self.weights, "bias": self.bias}

    @classmethod
    def from_dict(cls, payload: dict[str, object]) -> "BaselineLogisticModel":
        columns = payload.get("feature_columns")
        if columns != FEATURE_COLUMNS:
            raise ValueError("Model feature columns do not match current feature schema")
        return cls(weights=[float(value) for value in payload["weights"]], bias=float(payload["bias"]))


def train_validate_model(rows: list[FeatureRow], validation_fraction: float = 0.2) -> tuple[BaselineLogisticModel, ValidationMetrics]:
    if len(rows) < 10:
        raise ValueError("Need at least 10 feature rows to train and validate")
    split_index = max(1, int(len(rows) * (1 - validation_fraction)))
    split_index = min(split_index, len(rows) - 1)
    train_rows = rows[:split_index]
    validation_rows = rows[split_index:]

    model = BaselineLogisticModel()
    model.train(train_rows)
    metrics = validate_model(model, train_rows, validation_rows)
    return model, metrics


def validate_model(
    model: BaselineLogisticModel,
    train_rows: list[FeatureRow],
    validation_rows: list[FeatureRow],
) -> ValidationMetrics:
    true_positive = false_positive = true_negative = false_negative = 0
    for row in validation_rows:
        probability = model.predict_probability(feature_vector(row))
        predicted = 1 if probability >= 0.5 else 0
        actual = int(row.target or 0)
        if predicted == 1 and actual == 1:
            true_positive += 1
        elif predicted == 1 and actual == 0:
            false_positive += 1
        elif predicted == 0 and actual == 0:
            true_negative += 1
        else:
            false_negative += 1

    validation_count = len(validation_rows)
    correct = true_positive + true_negative
    positive_count = sum(int(row.target or 0) for row in validation_rows)
    precision_denominator = true_positive + false_positive
    recall_denominator = true_positive + false_negative
    return ValidationMetrics(
        samples=len(train_rows) + validation_count,
        train_samples=len(train_rows),
        validation_samples=validation_count,
        accuracy=round(correct / validation_count, 6) if validation_count else 0.0,
        precision=round(true_positive / precision_denominator, 6) if precision_denominator else 0.0,
        recall=round(true_positive / recall_denominator, 6) if recall_denominator else 0.0,
        positive_rate=round(positive_count / validation_count, 6) if validation_count else 0.0,
    )


def save_model(model: BaselineLogisticModel, metrics: ValidationMetrics, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"model": model.to_dict(), "metrics": asdict(metrics)}
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def load_model(path: Path) -> tuple[BaselineLogisticModel, ValidationMetrics]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    model = BaselineLogisticModel.from_dict(payload["model"])
    metrics = ValidationMetrics(**payload["metrics"])
    return model, metrics
