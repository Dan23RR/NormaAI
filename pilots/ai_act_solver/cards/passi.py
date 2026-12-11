"""Every passage the outcome cards quote, for NormaAI's citation check.

    poetry run python pilots/ai_act_solver/verify_quotes.py pilots/ai_act_solver/cards/passi.py

The ids are those the cards use. "version": "original" marks a passage of the act as
adopted in 2024 (texts/ai_act_original.json); every other passage is of the
consolidated text of 27 July 2026.
"""

CLAUSES = {
    "113.p2": {"article": "113", "quote": "It shall apply from 2 August 2026."},
    "113.b": {
        "article": "113",
        "quote": (
            "(b) Chapter III Section 4, Chapter V, Chapter VII and Chapter XII and Article 78 shall "
            "apply from 2 August 2025, with the exception of Article 101"
        ),
    },
    "113.c": {
        "article": "113",
        "quote": (
            "(c) Chapter III, Sections 1, 2, and 3, with the exception of Article 6(5), shall apply "
            "from: (i) 2 December 2027 as regards AI systems classified as high-risk pursuant to "
            "Article 6(2) and Annex III; and (ii) 2 August 2028 as regards AI systems classified as "
            "high-risk pursuant to Article 6(1) and Annex I"
        ),
    },
    "111.1": {
        "article": "111",
        "quote": (
            "Without prejudice to the application of Article 5 as referred to in Article 113(3), "
            "point (a), AI systems which are components of the large-scale IT systems established by "
            "the legal acts listed in Annex X that have been placed on the market or put into service "
            "before 2 August 2027 shall be brought into compliance with this Regulation by "
            "31 December 2030."
        ),
    },
    "111.2": {
        "article": "111",
        "quote": (
            "this Regulation shall apply to operators of high-risk AI systems, other than the systems "
            "referred to in paragraph 1 of this Article, that have been placed on the market or put "
            "into service before the date of application of Chapter III referred to in Article 113, "
            "only if, as from that date, those systems are subject to significant changes in their "
            "designs."
        ),
    },
    "111.2.a": {
        "article": "111",
        "quote": (
            "Without prejudice to the application of Article 5 as referred to in Article 113, third "
            "paragraph, point (a)"
        ),
    },
    "111.2.second": {
        "article": "111",
        "quote": (
            "In any case, the providers and deployers of high-risk AI systems intended to be used by "
            "public authorities shall take the necessary steps to comply with the requirements and "
            "obligations laid down in this Regulation by 2 August 2030."
        ),
    },
    "111.3": {
        "article": "111",
        "quote": (
            "Providers of general-purpose AI models that have been placed on the market before "
            "2 August 2025 shall take the necessary steps in order to comply with the obligations "
            "laid down in this Regulation by 2 August 2027."
        ),
    },
    "111.4": {
        "article": "111",
        "quote": (
            "Providers of AI systems, including general-purpose AI systems, generating synthetic "
            "audio, image, video or text content, that have been placed on the market before "
            "2 August 2026 shall take the necessary steps in order to comply with Article 50(2) by "
            "2 December 2026."
        ),
    },
    "6.1": {
        "article": "6",
        "quote": (
            "that AI system shall be considered to be high-risk where both of the following "
            "conditions are fulfilled"
        ),
    },
    "6.2": {
        "article": "6",
        "quote": (
            "In addition to the high-risk AI systems referred to in paragraph 1, AI systems referred "
            "to in Annex III shall be considered to be high-risk."
        ),
    },
    "6.3": {
        "article": "6",
        "quote": (
            "By derogation from paragraph 2, an AI system referred to in Annex III shall not be "
            "considered to be high-risk where it does not pose a significant risk of harm to the "
            "health, safety or fundamental rights of natural persons"
        ),
    },
    "6.4": {
        "article": "6",
        "quote": (
            "A provider who considers that an AI system referred to in Annex III is not high-risk "
            "shall document its assessment before that system is placed on the market or put into "
            "service. Such provider shall be subject to the registration obligation set out in "
            "Article 49(2)."
        ),
    },
    "6.5": {
        "article": "6",
        "quote": (
            "The Commission shall, after consulting the European Artificial Intelligence Board "
            "(the ‘Board’), and no later than 2 February 2026, provide guidelines specifying the "
            "practical implementation of this Article"
        ),
    },
    "50.2": {
        "article": "50",
        "quote": (
            "Providers of AI systems, including general-purpose AI systems, generating synthetic "
            "audio, image, video or text content, shall ensure that the outputs of the AI system are "
            "marked in a machine-readable format and detectable as artificially generated or "
            "manipulated."
        ),
    },
    "78.3.second": {
        "article": "78",
        "quote": (
            "When the law enforcement, immigration or asylum authorities are providers of high-risk "
            "AI systems referred to in point 1, 6 or 7 of Annex III, the technical documentation "
            "referred to in Annex IV shall remain within the premises of those authorities."
        ),
    },
    "78.3.second.access": {
        "article": "78",
        "quote": (
            "Those authorities shall ensure that the market surveillance authorities referred to in "
            "Article 74(8) and (9), as applicable, can, upon request, immediately access the "
            "documentation or obtain a copy thereof."
        ),
    },
    "1744.4": {
        "article": "1744:4",
        "quote": (
            "This Regulation shall enter into force on the third day following that of its "
            "publication in the Official Journal of the European Union."
        ),
    },
    "orig.111.2": {
        "article": "111",
        "version": "original",
        "quote": (
            "that have been placed on the market or put into service before 2 August 2026, only if, "
            "as from that date, those systems are subject to significant changes in their designs."
        ),
    },
    "orig.113.c": {
        "article": "113",
        "version": "original",
        "quote": (
            "(c) Article 6(1) and the corresponding obligations in this Regulation shall apply from "
            "2 August 2027."
        ),
    },
}
