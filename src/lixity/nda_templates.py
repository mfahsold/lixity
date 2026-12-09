"""Compact, plain-language confidentiality agreements for manuscript review.

Parameterized across the seven supported locales to eliminate copy-paste
template sprawl. Each draft covers essential fields, purpose, ownership,
exceptions, term/return-or-deletion, text-form consent, and a clear
non-legal-advice disclaimer.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class _NdaCopy:
    title: str
    fields: tuple[str, str, str, str, str]  # project, recipient, address, date, place
    purpose: tuple[str, str]
    rights: tuple[str, str]
    return_term: tuple[str, str]
    consent: str
    issued_by: str
    no_signature: str
    disclaimer: str
    colon: str = ":"


_LOCALES: dict[str, _NdaCopy] = {
    "en": _NdaCopy(
        title="Confidentiality agreement",
        fields=("Project", "Recipient", "Address", "Date", "Place"),
        purpose=(
            "Purpose and confidentiality",
            "Non-public drafts, notes and materials are shared solely for reading, feedback or "
            "editorial collaboration on this project. Treat them as confidential and do not share, "
            "publish or upload them to external services without the project representative's permission.",
        ),
        rights=(
            "Rights and exceptions",
            "Ownership, copyright and other rights stay with their holders; no publication rights or "
            "licenses are granted. These duties do not cover information that is public, lawfully known, "
            "independently developed or legally required or protected to disclose.",
        ),
        return_term=(
            "Term and return or deletion",
            "This agreement applies from the date above for the duration of the review or collaboration. "
            "On request or when collaboration ends, return or delete confidential copies within a "
            "reasonable time; confidentiality continues for routine backups or legally retained copies.",
        ),
        consent="Signature (or clear consent in text form, e.g. by email reply):",
        issued_by="Issued and sent by the project representative",
        no_signature="A separate handwritten signature is not required for this sent copy.",
        disclaimer="Note: Editable plain-language draft for editorial collaboration; not legal advice.",
    ),
    "de": _NdaCopy(
        title="Vertraulichkeitsvereinbarung",
        fields=("Projekt", "Empfangende Person", "Anschrift", "Datum", "Ort"),
        purpose=(
            "Zweck und Vertraulichkeit",
            "Nicht öffentliche Entwürfe, Notizen und Unterlagen werden ausschließlich für Testlesen, "
            "Feedback oder die Zusammenarbeit am Projekt geteilt. Behandeln Sie sie vertraulich und "
            "geben, veröffentlichen oder laden Sie sie nicht ohne Erlaubnis in externe Dienste hoch.",
        ),
        rights=(
            "Rechte und Ausnahmen",
            "Eigentum, Urheberrechte und sonstige Rechte bleiben bei ihren Inhabern; es werden keine "
            "Veröffentlichungs- oder Nutzungsrechte eingeräumt. Ausgenommen sind Informationen, die "
            "öffentlich, rechtmäßig bekannt, unabhängig entwickelt oder gesetzlich geschützt offenzulegen sind.",
        ),
        return_term=(
            "Laufzeit sowie Rückgabe oder Löschung",
            "Diese Vereinbarung gilt ab dem oben genannten Datum für die Dauer der Prüfung oder "
            "Zusammenarbeit. Geben Sie vertrauliche Kopien danach oder auf Verlangen innerhalb "
            "angemessener Frist zurück oder löschen Sie sie; für rechtmäßig aufbewahrte Kopien gilt "
            "die Vertraulichkeit fort.",
        ),
        consent="Unterschrift (oder Einverständnis in Textform, z. B. per E-Mail-Antwort):",
        issued_by="Versandt durch die projektverantwortliche Person",
        no_signature="Für diese versandte Fassung ist keine gesonderte handschriftliche Unterschrift erforderlich.",
        disclaimer="Hinweis: Bearbeitbarer Entwurf für die Zusammenarbeit am Manuskript; keine Rechtsberatung.",
    ),
    "fr": _NdaCopy(
        title="Accord de confidentialité",
        fields=("Projet", "Destinataire", "Adresse", "Date", "Lieu"),
        purpose=(
            "Objet et confidentialité",
            "Les brouillons, notes et documents non publics sont partagés uniquement pour la lecture, "
            "les retours ou la collaboration sur ce projet. Gardez-les confidentiels et ne les partagez, "
            "publiez ou chargez pas dans des services externes sans l'autorisation du responsable du projet.",
        ),
        rights=(
            "Droits et exceptions",
            "La propriété, les droits d'auteur et les autres droits restent à leurs titulaires ; aucun "
            "droit de publication ni aucune licence n'est accordé. Ces obligations excluent les informations "
            "publiques, légalement connues, développées indépendamment ou divulguées en vertu de la loi.",
        ),
        return_term=(
            "Durée, restitution ou suppression",
            "Cet accord s'applique à compter de la date ci-dessus pendant l'examen ou la collaboration. "
            "Sur demande ou à la fin de la collaboration, restituez ou supprimez les copies confidentielles "
            "dans un délai raisonnable ; la confidentialité subsiste pour les copies légalement conservées.",
        ),
        consent="Signature (ou consentement sous forme textuelle, p. ex. par e-mail) :",
        issued_by="Émis et envoyé par le responsable du projet",
        no_signature="Aucune signature manuscrite distincte n'est requise pour cet envoi.",
        disclaimer="Note : Modèle modifiable en langage clair pour la collaboration éditoriale ; ne constitue pas un avis juridique.",
        colon=" :",
    ),
    "es": _NdaCopy(
        title="Acuerdo de confidencialidad",
        fields=("Proyecto", "Persona destinataria", "Dirección", "Fecha", "Lugar"),
        purpose=(
            "Objeto y confidencialidad",
            "Los borradores, notas y materiales no públicos se comparten únicamente para lectura, "
            "comentarios o colaboración en este proyecto. Manténgalos confidenciales y no los comparta, "
            "publique ni cargue en servicios externos sin el permiso del responsable del proyecto.",
        ),
        rights=(
            "Derechos y excepciones",
            "La propiedad, los derechos de autor y los demás derechos permanecen con sus titulares; no se "
            "conceden derechos de publicación ni licencias. Estos deberes no cubren información pública, "
            "conocida lícitamente, desarrollada de forma independiente o divulgada por imperativo legal.",
        ),
        return_term=(
            "Duración y devolución o eliminación",
            "Este acuerdo se aplica desde la fecha indicada durante la revisión o colaboración. A petición "
            "o al finalizar, devuelva o elimine las copias confidenciales en un plazo razonable; la "
            "confidencialidad continúa para las copias conservadas lícitamente.",
        ),
        consent="Firma (o consentimiento en forma textual, p. ej. por correo electrónico):",
        issued_by="Emitido y enviado por el responsable del proyecto",
        no_signature="No se requiere una firma manuscrita aparte para esta copia enviada.",
        disclaimer="Nota: Borrador editable en lenguaje claro para colaboración editorial; no constituye asesoramiento jurídico.",
    ),
    "it": _NdaCopy(
        title="Accordo di riservatezza",
        fields=("Progetto", "Destinatario/a", "Indirizzo", "Data", "Luogo"),
        purpose=(
            "Scopo e riservatezza",
            "Bozze, appunti e materiali non pubblici sono condivisi solo per lettura, feedback o "
            "collaborazione a questo progetto. Mantienili riservati e non condividerli, pubblicarli o "
            "caricarli su servizi esterni senza il permesso del responsabile del progetto.",
        ),
        rights=(
            "Diritti ed eccezioni",
            "Proprietà, diritti d'autore e altri diritti rimangono ai titolari; non sono concessi diritti "
            "di pubblicazione né licenze. Gli obblighi non riguardano informazioni pubbliche, note "
            "lecitamente, sviluppate indipendentemente o divulgate per obbligo o tutela di legge.",
        ),
        return_term=(
            "Durata e restituzione o cancellazione",
            "Questo accordo si applica dalla data indicata per la durata dell'esame o della collaborazione. "
            "Su richiesta o al termine, restituisci o cancella le copie riservate entro un tempo ragionevole; "
            "la riservatezza prosegue per le copie conservate lecitamente.",
        ),
        consent="Firma (o consenso in forma testuale, ad es. con risposta via e-mail):",
        issued_by="Emesso e inviato dal responsabile del progetto",
        no_signature="Per questa copia inviata non è richiesta una firma autografa separata.",
        disclaimer="Nota: Bozza modificabile in linguaggio chiaro per la collaborazione editoriale; non costituisce consulenza legale.",
    ),
    "pt": _NdaCopy(
        title="Acordo de confidencialidade",
        fields=("Projeto", "Pessoa destinatária", "Endereço", "Data", "Local"),
        purpose=(
            "Finalidade e confidencialidade",
            "Versões preliminares, notas e materiais não públicos são partilhados apenas para leitura, "
            "comentários ou colaboração neste projeto. Mantenha-os confidenciais e não os partilhe, "
            "publique nem envie para serviços externos sem autorização do responsável pelo projeto.",
        ),
        rights=(
            "Direitos e exceções",
            "A propriedade, os direitos de autor e os demais direitos permanecem com os titulares; não são "
            "concedidos direitos de publicação nem licenças. Estes deveres não abrangem informações públicas, "
            "conhecidas licitamente, desenvolvidas de forma independente ou divulgadas por força de lei.",
        ),
        return_term=(
            "Vigência e devolução ou eliminação",
            "Este acordo aplica-se a partir da data acima durante a análise ou colaboração. A pedido ou no "
            "fim da colaboração, devolva ou elimine as cópias confidenciais num prazo razoável; a "
            "confidencialidade mantém-se para cópias conservadas licitamente.",
        ),
        consent="Assinatura (ou consentimento em forma textual, p. ex. por e-mail):",
        issued_by="Emitido e enviado pelo responsável pelo projeto",
        no_signature="Não é exigida uma assinatura manuscrita separada para esta cópia enviada.",
        disclaimer="Nota: Minuta editável em linguagem simples para colaboração editorial; não constitui aconselhamento jurídico.",
    ),
    "nl": _NdaCopy(
        title="Geheimhoudingsovereenkomst",
        fields=("Project", "Ontvanger", "Adres", "Datum", "Plaats"),
        purpose=(
            "Doel en vertrouwelijkheid",
            "Niet-openbare concepten, notities en materialen worden uitsluitend gedeeld voor proeflezen, "
            "feedback of samenwerking aan dit project. Behandel ze vertrouwelijk en deel, publiceer of "
            "upload ze niet naar externe diensten zonder toestemming van de projectverantwoordelijke.",
        ),
        rights=(
            "Rechten en uitzonderingen",
            "Eigendom, auteursrechten en overige rechten blijven bij hun rechthebbenden; er worden geen "
            "publicatierechten of licenties verleend. Deze plichten gelden niet voor informatie die "
            "openbaar, rechtmatig bekend, onafhankelijk ontwikkeld of wettelijk te openbaren is.",
        ),
        return_term=(
            "Looptijd en teruggave of verwijdering",
            "Deze overeenkomst geldt vanaf bovenstaande datum voor de duur van de beoordeling of "
            "samenwerking. Geef vertrouwelijke kopieën op verzoek of na afloop binnen een redelijke "
            "termijn terug of verwijder ze; voor rechtmatig bewaarde kopieën blijft geheimhouding gelden.",
        ),
        consent="Handtekening (of instemming in tekstvorm, bijv. per e-mailantwoord):",
        issued_by="Uitgegeven en verzonden door de projectverantwoordelijke",
        no_signature="Voor deze verzonden versie is geen afzonderlijke handgeschreven handtekening vereist.",
        disclaimer="Opmerking: Bewerkbaar concept in duidelijke taal voor redactionele samenwerking; geen juridisch advies.",
    ),
}


def _render_template(copy: _NdaCopy) -> str:
    project, recipient, address, date, place = copy.fields
    c = copy.colon
    return (
        f"{copy.title}\n\n"
        f"{project}{c} {{{{project_title}}}}\n"
        f"{recipient}{c} {{{{recipient_name}}}}\n"
        f"{address}{c} {{{{recipient_address}}}}\n"
        f"{date}{c} {{{{date}}}}\n"
        f"{place}{c} {{{{place}}}}\n\n"
        f"{copy.purpose[0]}\n{copy.purpose[1]}\n\n"
        f"{copy.rights[0]}\n{copy.rights[1]}\n\n"
        f"{copy.return_term[0]}\n{copy.return_term[1]}\n\n"
        f"{recipient}{c} {{{{recipient_name}}}}\n"
        f"{copy.consent}\n"
        f"{'_' * 72}\n"
        f"{date}{c} {'_' * 28}\n\n"
        f"{copy.issued_by}{c} {{{{project_author}}}}\n"
        f"{copy.no_signature}\n\n"
        f"{copy.disclaimer}\n"
    )


NDA_TEMPLATES: dict[str, str] = {lang: _render_template(copy) for lang, copy in _LOCALES.items()}
NDA_DOCUMENT_LABELS: dict[str, dict[str, str]] = {lang: {"title": copy.title} for lang, copy in _LOCALES.items()}
