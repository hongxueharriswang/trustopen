from django.apps import AppConfig

SEED_CRITERIA = {
    "best_answer": [
        ("correctness",   "Correctness",          "Factually correct?",               2.0),
        ("completeness",  "Completeness",         "Fully answers the question?",      1.5),
        ("clarity",       "Clarity",              "Easy to understand?",              1.0),
        ("evidence",      "Evidence",             "Sources and reasoning provided?",  1.5),
        ("usefulness",    "Practical Usefulness", "Actionable by the reader?",        1.0),
    ],
    "best_design": [
        ("innovation",    "Innovation",           "Novelty of the design",            1.0),
        ("functionality", "Functionality",        "Meets requirements",               2.0),
        ("feasibility",   "Feasibility",          "Can it be built?",                 1.5),
        ("cost",          "Cost Effectiveness",   "Affordability vs. alternatives",   1.0),
        ("sustainability","Sustainability",       "Long-term viability",              1.0),
        ("scalability",   "Scalability",          "Growth capacity",                  1.0),
        ("ux",            "User Experience",      "Usability and delight",            1.0),
    ],
    "best_speech": [
        ("clarity",       "Clarity",              "Clear and well-structured",        2.0),
        ("persuasiveness","Persuasiveness",       "Moves the audience",               2.0),
        ("originality",   "Originality",          "Fresh framing",                    1.0),
        ("engagement",    "Audience Engagement",  "Keeps attention",                  1.5),
        ("memorability",  "Memorability",         "Will be remembered",               1.0),
        ("impact",        "Overall Impact",       "Achieves its purpose",             2.0),
    ],
    "best_solution": [
        ("effectiveness","Effectiveness",         "Solves the problem",               2.0),
        ("feasibility",  "Feasibility",           "Practically implementable",        1.5),
        ("cost",         "Cost",                  "Economical",                       1.0),
        ("risk",         "Risk",                  "Low residual risk",                1.5),
        ("sustainability","Sustainability",       "Durable over time",                1.0),
        ("innovation",   "Innovation",            "Creative approach",                1.0),
        ("time_to_value","Time to Implementation", "Speed to value",                  1.0),
    ],
    "truth": [],
}

class WisdomConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "wisdom"

    def ready(self):
        from django.db.models.signals import post_migrate
        post_migrate.connect(self._seed, sender=self)

    def _seed(self, **kw):
        from .models import EvaluationCriterion
        for kind, rows in SEED_CRITERIA.items():
            for i, (slug, name, desc, weight) in enumerate(rows):
                EvaluationCriterion.objects.update_or_create(
                    kind=kind, slug=slug,
                    defaults={"name": name, "description": desc,
                              "weight": weight, "order": i},
                )
