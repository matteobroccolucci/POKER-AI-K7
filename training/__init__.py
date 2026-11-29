"""Offline training interfaces for simulation and human-versus-AI play."""

from training.table import TrainingSeat, TrainingTable, TrainingTableSnapshot, render_training_table_html
from training.ai_strategy import StrategyDecision, choose_ai_action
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
