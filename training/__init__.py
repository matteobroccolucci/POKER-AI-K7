"""Offline training interfaces for simulation and human-versus-AI play."""

from training.table import TrainingSeat, TrainingTable, TrainingTableSnapshot, render_training_table_html
from training.ai_strategy import StrategyDecision, choose_ai_action
from training.decision_review import DecisionReview, build_decision_review, render_decision_review_markdown
from training.tournament_session import TournamentTrainingSnapshot, TournamentStanding, TournamentTrainingSession
from training.human_vs_ai import (
    HumanActionRecord,
    HumanHandSummary,
    HumanSeatView,
    HumanVsAITable,
    HumanVsAISnapshot,
)

__all__ = [
    "TournamentTrainingSnapshot",
    "TournamentStanding",
    "TournamentTrainingSession",
    "DecisionReview",
    "build_decision_review",
    "render_decision_review_markdown",
    "StrategyDecision",
    "choose_ai_action",
    "HumanActionRecord",
    "HumanHandSummary",
    "HumanSeatView",
    "HumanVsAITable",
    "HumanVsAISnapshot",
    "TrainingSeat",
    "TrainingTable",
    "TrainingTableSnapshot",
    "render_training_table_html",
]
