"""Offline rule-based leak signals from G2 hand-history statistics.

Findings are review prompts, not proof of a strategic error or monetary loss.
No live-table access, real-time advice, or betting automation is performed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from analysis.advanced_hand_analysis import (
    AdvancedHandAnalysis,
    AdvancedPlayerSummary,
    AdvancedPositionSummary,
    Rate,
)


@dataclass(frozen=True)
class LeakThresholds:
    """Configurable heuristic thresholds and minimum sample sizes."""

    min_hands: int = 100
    min_preflop_opportunities: int = 30
    min_postflop_opportunities: int = 30
    high_vpip: float = 0.35
    low_pfr: float = 0.15
    min_vpip_pfr_gap: float = 0.15
    low_three_bet: float = 0.03
    high_fold_to_three_bet: float = 0.70
    low_flop_cbet: float = 0.40
    high_flop_cbet: float = 0.85
    high_fold_to_flop_cbet: float = 0.65
    low_postflop_aggression_frequency: float = 0.25

    def __post_init__(self) -> None:
        for name in (
            "min_hands",
            "min_preflop_opportunities",
            "min_postflop_opportunities",
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(f"{name} must be an integer")
            if value < 1:
                raise ValueError(f"{name} must be positive")
        for name in (
            "high_vpip",
            "low_pfr",
            "min_vpip_pfr_gap",
            "low_three_bet",
            "high_fold_to_three_bet",
            "low_flop_cbet",
            "high_flop_cbet",
            "high_fold_to_flop_cbet",
            "low_postflop_aggression_frequency",
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise TypeError(f"{name} must be a number")
            if not 0 <= value <= 1:
                raise ValueError(f"{name} must be between 0 and 1")
        if self.low_pfr > self.high_vpip:
            raise ValueError("low_pfr cannot exceed high_vpip")
        if self.low_flop_cbet > self.high_flop_cbet:
            raise ValueError("low_flop_cbet cannot exceed high_flop_cbet")


@dataclass(frozen=True)
class LeakFinding:
    code: str
    subject: str
    scope: str
    metric: str
    observed: float
    numerator: int
    opportunities: int
    threshold: float
    severity: str
    title: str
    explanation: str
    recommendation: str


@dataclass(frozen=True)
class LeakReport:
    subjects_analyzed: int
    findings: tuple[LeakFinding, ...]
    insufficient_sample: tuple[str, ...]
    thresholds: LeakThresholds


def _rate_finding(
    *,
    code: str,
    subject: str,
    scope: str,
    metric: str,
    rate: Rate,
    threshold: float,
    direction: str,
    minimum: int,
    title: str,
    explanation: str,
    recommendation: str,
) -> tuple[LeakFinding | None, str | None]:
    if rate.opportunities < minimum:
        return None, f"{subject}/{metric}: {rate.opportunities}/{minimum} opportunità minime"
    observed = rate.value
    if observed is None:
        return None, f"{subject}/{metric}: denominatore assente"
    triggered = observed < threshold if direction == "below" else observed > threshold
    if not triggered:
        return None, None
    distance = abs(observed - threshold)
    severity = "high" if distance >= 0.15 else "medium"
    return (
        LeakFinding(
            code=code,
            subject=subject,
            scope=scope,
            metric=metric,
            observed=observed,
            numerator=rate.numerator,
            opportunities=rate.opportunities,
            threshold=threshold,
            severity=severity,
            title=title,
            explanation=explanation,
            recommendation=recommendation,
        ),
        None,
    )


def _postflop_decisions(player: AdvancedPlayerSummary) -> int:
    return sum(
        street.bets + street.raises + street.calls + street.folds
        for street in player.streets
        if street.street in {"flop", "turn", "river"}
    )


def _player_findings(
    player: AdvancedPlayerSummary,
    thresholds: LeakThresholds,
) -> tuple[list[LeakFinding], list[str]]:
    findings: list[LeakFinding] = []
    insufficient: list[str] = []
    subject = player.player_id
    scope = "player"

    # VPIP/PFR are hand-level rates; their denominator is observed hands.
    if player.hands < thresholds.min_hands:
        insufficient.append(
            f"{subject}/VPIP-PFR: {player.hands}/{thresholds.min_hands} mani minime"
        )
    else:
        vpip = player.vpip.value
        pfr = player.pfr.value
        if (
            vpip is not None
            and pfr is not None
            and vpip > thresholds.high_vpip
            and pfr < thresholds.low_pfr
            and vpip - pfr >= thresholds.min_vpip_pfr_gap
        ):
            distance = min(
                vpip - thresholds.high_vpip,
                thresholds.low_pfr - pfr,
                (vpip - pfr) - thresholds.min_vpip_pfr_gap,
            )
            findings.append(
                LeakFinding(
                    code="PRE_FLOP_LOOSE_PASSIVE",
                    subject=subject,
                    scope=scope,
                    metric="vpip_pfr_gap",
                    observed=vpip - pfr,
                    numerator=player.vpip_hands - player.pfr_hands,
                    opportunities=player.hands,
                    threshold=thresholds.min_vpip_pfr_gap,
                    severity="high" if distance >= 0.10 else "medium",
                    title="Possibile profilo preflop loose-passive",
                    explanation=(
                        f"VPIP {vpip:.1%}, PFR {pfr:.1%}: molte entrate volontarie "
                        "rispetto ai rilanci osservati."
                    ),
                    recommendation=(
                        "Rivedere i call preflop, soprattutto fuori posizione, "
                        "e verificare quali mani siano preferibili come raise o fold."
                    ),
                )
            )

    checks = (
        (
            "THREE_BET_LOW",
            "three_bet",
            player.three_bet,
            thresholds.low_three_bet,
            "below",
            "Possibile frequenza di 3-bet bassa",
            "La frequenza di 3-bet osservata è sotto la soglia configurata.",
            "Rivedere le opportunità di 3-bet per posizione e contro il range di apertura.",
        ),
        (
            "FOLD_TO_THREE_BET_HIGH",
            "fold_to_three_bet",
            player.fold_to_three_bet,
            thresholds.high_fold_to_three_bet,
            "above",
            "Possibile eccesso di fold contro 3-bet",
            "La quota di fold nelle risposte osservate a una 3-bet supera la soglia.",
            "Controllare range di apertura, posizioni e difesa contro 3-bet.",
        ),
        (
            "FLOP_CBET_LOW",
            "flop_cbet",
            player.flop_cbet,
            thresholds.low_flop_cbet,
            "below",
            "Possibile continuation bet al flop troppo bassa",
            "La frequenza di c-bet al flop è sotto la soglia configurata.",
            "Rivedere texture del board, numero di avversari e vantaggio di range prima di c-bettare.",
        ),
        (
            "FLOP_CBET_HIGH",
            "flop_cbet",
            player.flop_cbet,
            thresholds.high_flop_cbet,
            "above",
            "Possibile continuation bet al flop troppo alta",
            "La frequenza di c-bet al flop supera la soglia configurata.",
            "Rivedere i check-back su board sfavorevoli e contro più avversari.",
        ),
        (
            "FOLD_TO_FLOP_CBET_HIGH",
            "fold_to_flop_cbet",
            player.fold_to_flop_cbet,
            thresholds.high_fold_to_flop_cbet,
            "above",
            "Possibile eccesso di fold contro c-bet al flop",
            "La quota di fold nelle risposte registrate a una c-bet supera la soglia.",
            "Rivedere quali board e quali range consentono una difesa più ampia.",
        ),
    )
    for code, metric, rate, threshold, direction, title, explanation, recommendation in checks:
        finding, missing = _rate_finding(
            code=code,
            subject=subject,
            scope=scope,
            metric=metric,
            rate=rate,
            threshold=threshold,
            direction=direction,
            minimum=thresholds.min_preflop_opportunities
            if metric in {"three_bet", "fold_to_three_bet"}
            else thresholds.min_postflop_opportunities,
            title=title,
            explanation=explanation,
            recommendation=recommendation,
        )
        if finding:
            findings.append(finding)
        if missing:
            insufficient.append(missing)

    postflop_n = _postflop_decisions(player)
    afq = player.postflop_aggression_frequency
    if postflop_n < thresholds.min_postflop_opportunities:
        insufficient.append(
            f"{subject}/postflop_aggression_frequency: "
            f"{postflop_n}/{thresholds.min_postflop_opportunities} decisioni minime"
        )
    elif afq is not None and afq < thresholds.low_postflop_aggression_frequency:
        findings.append(
            LeakFinding(
                code="POSTFLOP_AGGRESSION_LOW",
                subject=subject,
                scope=scope,
                metric="postflop_aggression_frequency",
                observed=afq,
                numerator=sum(
                    street.bets + street.raises
                    for street in player.streets
                    if street.street in {"flop", "turn", "river"}
                ),
                opportunities=postflop_n,
                threshold=thresholds.low_postflop_aggression_frequency,
                severity="high" if thresholds.low_postflop_aggression_frequency - afq >= 0.15 else "medium",
                title="Possibile aggressività postflop bassa",
                explanation="La quota di azioni aggressive postflop è sotto la soglia configurata.",
                recommendation="Rivedere spot di value bet e bluff, separando texture, posizione e numero di avversari.",
            )
        )
    return findings, insufficient


def _position_findings(
    position: AdvancedPositionSummary,
    thresholds: LeakThresholds,
) -> tuple[list[LeakFinding], list[str]]:
    findings: list[LeakFinding] = []
    insufficient: list[str] = []
    subject = position.position
    if position.hands < thresholds.min_hands:
        insufficient.append(
            f"posizione {subject}: {position.hands}/{thresholds.min_hands} mani minime"
        )
        return findings, insufficient

    checks = (
        ("THREE_BET_LOW", "three_bet", position.three_bet, thresholds.low_three_bet, "below",
         "Possibile frequenza di 3-bet bassa", "Rivedere le opportunità di 3-bet per questa posizione."),
        ("FOLD_TO_THREE_BET_HIGH", "fold_to_three_bet", position.fold_to_three_bet,
         thresholds.high_fold_to_three_bet, "above", "Possibile eccesso di fold contro 3-bet",
         "Rivedere i range di difesa contro 3-bet per questa posizione."),
        ("FLOP_CBET_LOW", "flop_cbet", position.flop_cbet, thresholds.low_flop_cbet, "below",
         "Possibile continuation bet al flop troppo bassa", "Rivedere i board e gli spot di c-bet in questa posizione."),
        ("FLOP_CBET_HIGH", "flop_cbet", position.flop_cbet, thresholds.high_flop_cbet, "above",
         "Possibile continuation bet al flop troppo alta", "Rivedere i check-back possibili in questa posizione."),
        ("FOLD_TO_FLOP_CBET_HIGH", "fold_to_flop_cbet", position.fold_to_flop_cbet,
         thresholds.high_fold_to_flop_cbet, "above", "Possibile eccesso di fold contro c-bet al flop",
         "Rivedere le difese contro c-bet in questa posizione."),
    )
    for code, metric, rate, threshold, direction, title, recommendation in checks:
        finding, missing = _rate_finding(
            code=code,
            subject=subject,
            scope="position",
            metric=metric,
            rate=rate,
            threshold=threshold,
            direction=direction,
            minimum=thresholds.min_preflop_opportunities
            if metric in {"three_bet", "fold_to_three_bet"}
            else thresholds.min_postflop_opportunities,
            title=title,
            explanation=f"Segnale rilevato nel campione della posizione {subject}.",
            recommendation=recommendation,
        )
        if finding:
            findings.append(finding)
        if missing:
            insufficient.append(f"posizione {subject}/{missing}")
    return findings, insufficient


def find_leaks(
    analysis: AdvancedHandAnalysis,
    *,
    thresholds: LeakThresholds | None = None,
    include_positions: bool = True,
) -> LeakReport:
    """Return heuristic leak signals from an offline G2 analysis.

    The report never estimates money lost. It reports observed rates, counts,
    thresholds, and review suggestions only. Low sample sizes are listed
    separately and never converted into negative findings.
    """
    if not isinstance(analysis, AdvancedHandAnalysis):
        raise TypeError("analysis must be an AdvancedHandAnalysis")
    if thresholds is None:
        thresholds = LeakThresholds()
    if not isinstance(thresholds, LeakThresholds):
        raise TypeError("thresholds must be a LeakThresholds object")
    if not isinstance(include_positions, bool):
        raise TypeError("include_positions must be a bool")

    findings: list[LeakFinding] = []
    insufficient: list[str] = []
    for player in analysis.players:
        player_findings, player_insufficient = _player_findings(player, thresholds)
        findings.extend(player_findings)
        insufficient.extend(player_insufficient)
    if include_positions:
        for position in analysis.positions:
            position_leaks, position_insufficient = _position_findings(position, thresholds)
            findings.extend(position_leaks)
            insufficient.extend(position_insufficient)

    severity_order = {"high": 0, "medium": 1}
    findings.sort(
        key=lambda item: (
            severity_order[item.severity],
            item.scope,
            item.subject,
            item.code,
        )
    )
    return LeakReport(
        subjects_analyzed=len(analysis.players) + (len(analysis.positions) if include_positions else 0),
        findings=tuple(findings),
        insufficient_sample=tuple(sorted(set(insufficient))),
        thresholds=thresholds,
    )
