"""One-click sample cases. Their ground truth (what regulators later did) is shown only
after a decision, via the 'Reveal' panel, so it never leaks into the agents."""

SUICIDALITY = ["SUICIDAL IDEATION", "SUICIDE ATTEMPT", "COMPLETED SUICIDE", "SUICIDAL BEHAVIOUR", "DEPRESSION SUICIDAL"]

SAMPLES = [
    {
        "id": "naion",
        "title": "Ozempic & sudden vision loss",
        "subtitle": "Semaglutide + NAION, as of 30 Sep 2024",
        "drugs": ["semaglutide"],
        "as_of": "2024-09-30",
        "focus_pts": [["OPTIC ISCHAEMIC NEUROPATHY"]],
        "outcome": {
            "truth": "positive",
            "summary": "EMA's safety committee (PRAC) concluded on 6 June 2025 that NAION is a very rare side effect "
                       "of semaglutide medicines, and asked for the product information to be updated.",
            "date": "2025-06-06",
            "source": "https://www.ema.europa.eu/en/news/prac-concludes-eye-condition-naion-very-rare-side-effect-semaglutide-medicines-ozempic-rybelsus-wegovy",
        },
    },
    {
        "id": "thyroid",
        "title": "Thyroid cancer: real risk or reporting bias?",
        "subtitle": "Semaglutide + thyroid cancer, as of 30 Sep 2023",
        "drugs": ["semaglutide"],
        "as_of": "2023-09-30",
        "focus_pts": [["THYROID CANCER", "MEDULLARY THYROID CANCER", "PAPILLARY THYROID CANCER"]],
        "outcome": {
            "truth": "negative",
            "summary": "EMA's safety committee (PRAC) assessed this signal and on 26 October 2023 concluded that the "
                       "available evidence does not support a causal link between GLP-1 receptor agonists and thyroid "
                       "cancer; no product-information update was needed.",
            "date": "2023-10-26",
            "source": "https://www.ema.europa.eu/en/news/meeting-highlights-pharmacovigilance-risk-assessment-committee-prac-23-26-october-2023",
        },
    },
    {
        "id": "suicidality",
        "title": "Suicidal thoughts: a new risk?",
        "subtitle": "Semaglutide + suicidality, as of 30 Jun 2023",
        "drugs": ["semaglutide"],
        "as_of": "2023-06-30",
        "focus_pts": [SUICIDALITY],
        "outcome": {
            "truth": "negative",
            "summary": "EMA's PRAC assessed this signal from July 2023 and on 12 April 2024 concluded that the available evidence does not support a causal "
                       "association between GLP-1 receptor agonists and suicidal thoughts or actions.",
            "date": "2024-04-12",
            "source": "https://pharmaceutical-journal.com/article/news/ema-finds-no-link-between-glp-1-receptor-agonists-and-suicidal-thoughts",
        },
    },
]
