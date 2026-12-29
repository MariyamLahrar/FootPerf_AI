"""Periodes demandees en francais -> intervalles de dates reellement appliques aux calculs.

Formes reconnues (texte normalise, sans accents) :
- « aujourd'hui », « hier », « cette semaine », « la semaine derniere », « ce mois-ci », « le mois dernier » ;
- « les 7 / 30 derniers jours », « les 3 / 6 derniers mois », « les 3 dernieres semaines » (chiffres ou lettres) ;
- « depuis le debut de la saison », « cette saison » ;
- un mois precis (« en novembre », « novembre 2026 ») ; deux mois cites = deux periodes a comparer ;
- un intervalle (« du 01/11 au 15/12 », « entre le 1er novembre et le 15 decembre ») ;
- « les 2 / 5 derniers matchs », « le dernier match » ; « le dernier entrainement ».

La date de reference est la date locale du serveur (``date.today()``), celle des questionnaires et des RPE.
Une periode non reconnue n'est jamais remplacee silencieusement : l'outil indique la periode par defaut utilisee.
"""
from __future__ import annotations

import calendar
import re
from dataclasses import dataclass
from datetime import date, timedelta

MONTHS = {"janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7, "aout": 8,
          "septembre": 9, "octobre": 10, "novembre": 11, "decembre": 12}
MONTH_LABELS = {v: k for k, v in MONTHS.items()} | {2: "février", 8: "août", 12: "décembre"}
WORD_NUMBERS = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8,
                "neuf": 9, "dix": 10, "douze": 12, "quinze": 15, "vingt": 20, "trente": 30}
NUMBER = r"(\d{1,3}|" + "|".join(WORD_NUMBERS) + r")"
MONTH_RE = "|".join(MONTHS)


@dataclass(frozen=True)
class Period:
    start: date | None  # None : depuis toujours
    end: date
    label: str
    last_matches: int | None = None  # « les N derniers matchs » : nombre de matchs, dates resolues par l'outil
    last_session: bool = False

    @property
    def days(self) -> int | None:
        return None if self.start is None else (self.end - self.start).days + 1


def _n(raw: str) -> int:
    return int(raw) if raw.isdigit() else WORD_NUMBERS[raw]


def season_start(today: date) -> date:
    """Saison sportive du 1er juillet au 30 juin (saisons « 2026-2027 » de la base)."""
    return date(today.year if today.month >= 7 else today.year - 1, 7, 1)


def _month_period(month: int, year: int | None, today: date) -> Period:
    if year is None:  # mois le plus recent deja commence
        year = today.year if month <= today.month else today.year - 1
    start = date(year, month, 1)
    end = min(date(year, month, calendar.monthrange(year, month)[1]), today)
    return Period(start, end, f"{MONTH_LABELS[month]} {year}")


def _minus_months(day: date, months: int) -> date:
    month = day.month - months
    year = day.year + (month - 1) // 12
    month = (month - 1) % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def _date(raw_day: str, raw_month: str, raw_year: str | None, today: date) -> date | None:
    try:
        month = int(raw_month) if raw_month.isdigit() else MONTHS[raw_month]
        year = int(raw_year) if raw_year else today.year
        if year < 100:
            year += 2000
        value = date(year, month, int(raw_day))
        if raw_year is None and value > today:  # « le 15/12 » en janvier : annee precedente
            value = date(year - 1, month, int(raw_day))
        return value
    except (ValueError, KeyError):
        return None


DATE_RE = rf"(\d{{1,2}})(?:er)?(?:[/.-](\d{{1,2}})|\s+({MONTH_RE}))(?:[/.\s-](\d{{2,4}}))?"


def parse(n: str, today: date | None = None) -> list[Period]:
    """Periodes citees dans le texte normalise ``n`` (0, 1 ou 2 ; deux = comparaison)."""
    today = today or date.today()
    # intervalle explicite
    m = re.search(rf"(?:du|entre le|entre|depuis le)\s+{DATE_RE}\s+(?:au|et le|et|jusqu'au)\s+{DATE_RE}", n)
    if m:
        g = m.groups()
        first = _date(g[0], g[1] or g[2], g[3], today)
        second = _date(g[4], g[5] or g[6], g[7], today)
        if first and second:
            start, end = sorted((first, second))
            return [Period(start, min(end, today), f"du {start:%d/%m/%Y} au {min(end, today):%d/%m/%Y}")]
    m = re.search(rf"\b(?:les|ses|mes|nos|des)?\s*{NUMBER}\s+derniers\s+matchs?", n)
    if m:
        count = _n(m.group(1))
        return [Period(None, today, f"{count} derniers matchs joués", last_matches=count)]
    if re.search(r"\b(dernier match|match precedent|dernier rencontre|derniere rencontre)\b", n):
        return [Period(None, today, "dernier match joué", last_matches=1)]
    if re.search(r"\b(dernier entrainement|derniere seance)\b", n):
        return [Period(None, today, "dernière séance", last_session=True)]
    # mois cites (deux mois = comparaison)
    months = [(MONTHS[mm.group(1)], int(mm.group(2)) if mm.group(2) else None)
              for mm in re.finditer(rf"\b({MONTH_RE})\b(?:\s+(20\d\d))?", n)]
    if months:
        periods = [_month_period(month, year, today) for month, year in months[:2]]
        return sorted(periods, key=lambda p: p.start)
    m = re.search(rf"\b{NUMBER}\s+derni(?:er|ere)s?\s+(jours?|semaines?|mois)\b", n)
    if m:
        count, unit = _n(m.group(1)), m.group(2)
        if unit.startswith("jour"):
            start = today - timedelta(days=count - 1)
        elif unit.startswith("semaine"):
            start = today - timedelta(days=7 * count - 1)
        else:
            start = _minus_months(today, count) + timedelta(days=1)
        label = {"j": f"{count} derniers jours", "s": f"{count} dernières semaines", "m": f"{count} derniers mois"}[unit[0]]
        current = Period(start, today, label)
        # « les 3 derniers mois avec / et les 3 mois precedents » : deux fenetres consecutives de meme duree
        if re.search(rf"(?:{NUMBER}\s+)?(jours?|semaines?|mois)\s+(precedents?|precedentes?|d'avant)|periode precedente",
                     n[m.end():]):
            before = previous_period(current)
            if before is not None:
                return [Period(before.start, before.end, f"{count} {unit if unit.endswith(('s', 'x')) or count < 2 else unit + 's'} {'précédentes' if unit.startswith('semaine') else 'précédents'} "
                               f"(du {before.start:%d/%m/%Y} au {before.end:%d/%m/%Y})"), current]
        return [current]
    if re.search(r"\b(dernier mois|mois dernier|mois precedent)\b", n):
        first = (today.replace(day=1) - timedelta(days=1)).replace(day=1)
        return [_month_period(first.month, first.year, today)]
    if re.search(r"\b(ce mois|ce mois-ci)\b", n):
        return [Period(today.replace(day=1), today, "mois en cours")]
    if re.search(r"\b(semaine derniere|semaine precedente)\b", n):
        monday = today - timedelta(days=today.weekday() + 7)
        return [Period(monday, monday + timedelta(days=6), "semaine dernière")]
    if re.search(r"\bcette semaine\b", n):
        return [Period(today - timedelta(days=today.weekday()), today, "semaine en cours")]
    if re.search(r"\bhier\b", n):
        return [Period(today - timedelta(days=1), today - timedelta(days=1), "hier")]
    if re.search(r"\baujourd'?hui\b|\bdu jour\b", n):
        return [Period(today, today, "aujourd'hui")]
    if re.search(r"\b(debut de (la )?saison|cette saison|la saison|de la saison|sur la saison|saison en cours)\b", n):
        start = season_start(today)
        return [Period(start, today, f"depuis le début de la saison ({start:%d/%m/%Y})")]
    return []


def wants_custom_range_without_dates(n: str) -> bool:
    """« entre deux dates » sans les dates : il faut les demander plutot que deviner."""
    return bool(re.search(r"(deux|2) dates|dates personnalisees|periode personnalisee|intervalle", n)) and not re.search(r"\d", n)


def previous_period(period: Period) -> Period | None:
    """Periode precedente de meme duree (« et le mois precedent ? »)."""
    if period.start is None or period.last_matches:
        return None
    if period.start.day == 1 and (period.end.month == period.start.month):
        first = (period.start - timedelta(days=1)).replace(day=1)
        return _month_period(first.month, first.year, period.start)
    length = (period.end - period.start).days + 1
    end = period.start - timedelta(days=1)
    start = end - timedelta(days=length - 1)
    return Period(start, end, f"du {start:%d/%m/%Y} au {end:%d/%m/%Y}")


def coverage_note(period: Period, first_data: date | None, last_data: date | None) -> str | None:
    """Ecart entre la periode demandee et la periode couverte par les donnees (jamais masque)."""
    if first_data is None:
        return f"Aucune donnée sur la période demandée ({period.label})."
    if period.start is not None and first_data > period.start + timedelta(days=6):
        return (f"Période demandée : {period.label} ; les données disponibles ne couvrent que du "
                f"{first_data:%d/%m/%Y} au {(last_data or first_data):%d/%m/%Y}.")
    return None
