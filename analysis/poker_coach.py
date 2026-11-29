"""Offline coaching plans built from G2 statistics and G3 review signals.

The coach prioritizes study topics and proposes post-session drills. It does
not recommend actions during play, infer missing actions, or estimate money lost.
"""
from __future__ import annotations
from dataclasses import dataclass
from analysis.advanced_hand_analysis import AdvancedHandAnalysis
from analysis.leak_finder import LeakFinding, LeakReport

@dataclass(frozen=True)
class StudyRecommendation:
    """A post-session learning task linked to one observed review signal."""
    code: str
    subject: str
    scope: str
    priority: str
    title: str
    evidence: str
    study_focus: str
    exercise: str
    progress_check: str

@dataclass(frozen=True)
class CoachReport:
    """Immutable offline coaching report with explicit sample limitations."""
    hands_analyzed: int
    subjects_analyzed: int
    findings_count: int
    high_priority_count: int
    recommendations: tuple[StudyRecommendation, ...]
    insufficient_sample: tuple[str, ...]
    summary: str

_STUDY_GUIDES = {
    "PRE_FLOP_LOOSE_PASSIVE": (
        "Costruzione dei range preflop e selezione call/raise/fold",
        "Raggruppa 20–30 mani preflop in cui hai chiamato: annota posizione, "
        "raiser, numero di giocatori e piano postflop; confrontale con un range "
        "di studio adatto al formato e allo stack.",
        "Ricalcola VPIP/PFR e il loro divario su un nuovo campione comparabile.",
    ),
    "THREE_BET_LOW": (
        "Range di 3-bet per posizione e contro il range di apertura",
        "Seleziona 20 opportunità registrate di risposta a un open-raise; "
        "classifica le mani in value, bluff candidate e fold, poi confronta "
        "la classificazione con una fonte strategica coerente con il tuo limite.",
        "Confronta frequenza e composizione delle 3-bet per posizione su un "
        "campione successivo con denominatore adeguato.",
    ),
    "FOLD_TO_THREE_BET_HIGH": (
        "Difesa contro 3-bet: range, posizione e profondità dello stack",
        "Rivedi 20 mani in cui hai affrontato una 3-bet; annota posizione, "
        "size, stack effettivo e mano. Separa le decisioni di fold, call e 4-bet "
        "senza assumere che una frequenza più alta sia sempre sbagliata.",
        "Ricontrolla fold-to-3-bet per posizione e per condizioni comparabili.",
    ),
    "FLOP_CBET_LOW": (
        "Selezione dei flop per continuation bet",
        "Rivedi 20 flop da aggressore preflop; annota texture, numero di "
        "avversari e vantaggio di range. Distingui bet, check e motivazione.",
        "Confronta la frequenza di c-bet insieme alle texture e al numero "
        "di avversari, non come percentuale isolata.",
    ),
    "FLOP_CBET_HIGH": (
        "Selezione dei check-back e controllo della frequenza di c-bet",
        "Rivedi 20 flop in cui hai c-bettato; individua board multiway o "
        "texture in cui il check può proteggere il range e controllare il piatto.",
        "Confronta c-bet e check-back su campioni classificati per texture.",
    ),
    "FOLD_TO_FLOP_CBET_HIGH": (
        "Difesa del flop contro continuation bet",
        "Rivedi 20 risposte a c-bet; annota posizione, size, texture, equity "
        "stimata e possibilità di call o raise. Distingui fold corretti da "
        "fold potenzialmente troppo frequenti.",
        "Confronta fold-to-c-bet per posizione, size e texture quando i dati "
        "offline disponibili lo consentono.",
    ),
    "POSTFLOP_AGGRESSION_LOW": (
        "Equilibrio tra value bet, bluff e linee passive postflop",
        "Seleziona 20 decisioni postflop registrate; per ciascuna descrivi "
        "quali mani peggiori possono chiamare, quali migliori possono foldare "
        "e quali carte future cambiano il piano.",
        "Rivedi AFq con il numero di decisioni e separa flop, turn e river "
        "prima di trarre conclusioni.",
    ),
}

def _validate_report_consistency(analysis: AdvancedHandAnalysis, leak_report: LeakReport) -> None:
    players = {item.player_id for item in analysis.players}
    positions = {item.position for item in analysis.positions}
    for finding in leak_report.findings:
        if not isinstance(finding, LeakFinding):
            raise TypeError("leak_report.findings must contain LeakFinding objects")
        if finding.scope == "player" and finding.subject not in players:
            raise ValueError("leak report contains a player absent from the analysis")
        if finding.scope == "position" and finding.subject not in positions:
            raise ValueError("leak report contains a position absent from the analysis")
        if finding.scope not in {"player", "position"}:
            raise ValueError("finding scope must be player or position")
        if finding.code not in _STUDY_GUIDES:
            raise ValueError(f"unsupported leak finding code: {finding.code}")

def build_coaching_report(
    analysis: AdvancedHandAnalysis,
    leak_report: LeakReport,
    *,
    max_recommendations: int = 5,
) -> CoachReport:
    """Create a bounded, deterministic study plan from offline G2/G3 outputs."""
    if not isinstance(analysis, AdvancedHandAnalysis):
        raise TypeError("analysis must be an AdvancedHandAnalysis")
    if not isinstance(leak_report, LeakReport):
        raise TypeError("leak_report must be a LeakReport")
    if isinstance(max_recommendations, bool) or not isinstance(max_recommendations, int):
        raise TypeError("max_recommendations must be an integer")
    if max_recommendations < 0:
        raise ValueError("max_recommendations cannot be negative")
    _validate_report_consistency(analysis, leak_report)

    recommendations = []
    for finding in leak_report.findings[:max_recommendations]:
        focus, exercise, progress_check = _STUDY_GUIDES[finding.code]
        recommendations.append(StudyRecommendation(
            code=finding.code,
            subject=finding.subject,
            scope=finding.scope,
            priority=finding.severity,
            title=finding.title,
            evidence=(
                f"{finding.metric}: {finding.observed:.1%} "
                f"({finding.numerator}/{finding.opportunities}); "
                f"soglia euristica {finding.threshold:.1%}"
            ),
            study_focus=focus,
            exercise=exercise,
            progress_check=progress_check,
        ))

    high_priority = sum(item.severity == "high" for item in leak_report.findings)
    if analysis.hands_analyzed == 0:
        summary = "Nessuna mano analizzata: importa uno storico prima di creare un piano."
    elif not leak_report.findings and leak_report.insufficient_sample:
        summary = (
            "Nessun segnale G3 sufficientemente supportato. "
            "Il campione è ancora limitato: raccogli altre mani prima di valutare "
            "l'assenza di leak."
        )
    elif not leak_report.findings:
        summary = (
            "G3 non ha rilevato segnali oltre le soglie configurate. "
            "Non equivale a una certificazione dell'assenza di leak."
        )
    else:
        summary = (
            f"Individuate {len(leak_report.findings)} aree di revisione; "
            f"{len(recommendations)} inserite nel piano, "
            f"{high_priority} con priorità alta."
        )
    return CoachReport(
        hands_analyzed=analysis.hands_analyzed,
        subjects_analyzed=leak_report.subjects_analyzed,
        findings_count=len(leak_report.findings),
        high_priority_count=high_priority,
        recommendations=tuple(recommendations),
        insufficient_sample=leak_report.insufficient_sample,
        summary=summary,
    )
