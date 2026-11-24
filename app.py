"""Interface Streamlit d'Expo Presto."""

import logging

import streamlit as st

from core.ai import (
    ExpoPrestoError,
    ExportError,
    ExposeRequest,
    estimate_speaking_minutes,
    generate_expose,
)
from core.config import load_settings, school_identity
from core.docx_generator import (
    build_download_filename,
    find_word_template,
    generate_docx,
    save_local_copy,
)
from core.numbering import (
    DEFAULT_PART_NUMBERING,
    DEFAULT_SUB_NUMBERING,
    PART_NUMBERINGS,
    SUB_NUMBERINGS,
)
from core.outline import OutlineError, parse_outline
from core.pptx_generator import generate_pptx
from core.schemas import Expose

logging.basicConfig(level=logging.INFO)

AUDIENCES = ("Collège", "Lycée", "Université", "Professionnel")
LANGUAGES = ("Français", "Anglais", "Espagnol", "Allemand", "Italien")
FORMATS = ("Word (.docx)", "PowerPoint (.pptx)", "Word et PowerPoint")
DETAIL_LEVELS = ("Simple", "Standard", "Détaillé")
WORD_FORMAT = "Word (.docx)"
POWERPOINT_FORMAT = "PowerPoint (.pptx)"

RESULT_EXPOSE = "result_expose"
RESULT_DOCX = "result_docx"
RESULT_FILENAME = "result_filename"
RESULT_PPTX = "result_pptx"
RESULT_PPTX_NAME = "result_pptx_name"
RESULT_SAVED = "result_saved"


def _form_defaults() -> dict:
    identity = school_identity()
    return {
        "theme": "",
        "audience": AUDIENCES[0],
        "duration_minutes": 10,
        "page_count": 4,
        "language": LANGUAGES[0],
        "output_format": WORD_FORMAT,
        "detail_level": "Standard",
        "part_numbering": DEFAULT_PART_NUMBERING,
        "sub_numbering": DEFAULT_SUB_NUMBERING,
        "imposed_plan": "",
        "include_speaker_notes": False,
        "recent_sources": False,
        "save_locally": False,
        "country": identity["country"],
        "ministry": identity["ministry"],
        "establishment": identity["school"],
        "place": identity["place"],
        "subject": identity["subject"],
        "academic_year": identity["year"],
        "group_members": "",
        "supervisor": "",
        "extra_instructions": "",
    }

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
PPTX_MIME = "application/vnd.openxmlformats-officedocument.presentationml.presentation"


def main() -> None:
    """Affiche le formulaire, lance la génération et propose le téléchargement."""
    _configure_page()
    _ensure_form_state()
    _render_header()

    settings = load_settings()
    if not settings.openai_api_key:
        st.warning(
            "Aucune clé API détectée. Créez un fichier .env à partir de "
            ".env.example et renseignez OPENAI_API_KEY, puis relancez l'application."
        )
    else:
        st.caption(f"Modèle configuré : {settings.openai_model}")
    if find_word_template() is not None:
        st.caption(
            "Modèle Word détecté : modele_expose.docx. "
            "Il sert de base au fichier .docx."
        )

    submitted = _render_form()
    _render_reset()

    if submitted:
        _clear_result()
        request = _read_request()
        if request is None:
            st.warning("Indiquez un thème pour générer l'exposé.")
        else:
            _generate(request)

    _render_result()


def _configure_page() -> None:
    st.set_page_config(page_title="Expo Presto", page_icon="📄", layout="centered")


def _ensure_form_state() -> None:
    for key, value in _form_defaults().items():
        st.session_state.setdefault(key, value)


def _render_header() -> None:
    st.title("Expo Presto")
    st.subheader("Un thème. Un exposé. Presto.")
    st.info(
        "Le contenu généré doit être relu avant toute utilisation. "
        "Les sources proposées sont des pistes à vérifier : elles peuvent être "
        "incomplètes ou inexactes."
    )


def _render_form() -> bool:
    with st.form("expose_form"):
        st.text_input("Thème de l'exposé", key="theme", max_chars=500)
        st.selectbox("Public visé", AUDIENCES, key="audience")
        duration_column, pages_column = st.columns(2)
        with duration_column:
            st.number_input(
                "Durée de l'exposé en minutes",
                min_value=1,
                max_value=90,
                step=1,
                key="duration_minutes",
            )
        with pages_column:
            st.number_input(
                "Nombre de pages souhaité",
                min_value=1,
                max_value=20,
                step=1,
                key="page_count",
            )
        st.selectbox("Langue", LANGUAGES, key="language")
        format_column, detail_column = st.columns(2)
        with format_column:
            st.selectbox("Format", FORMATS, key="output_format")
        with detail_column:
            st.selectbox(
                "Niveau de détail",
                DETAIL_LEVELS,
                key="detail_level",
                help=(
                    "Simple va à l'essentiel. "
                    "Détaillé développe les exemples et les nuances."
                ),
            )
        number_column, sub_column = st.columns(2)
        with number_column:
            st.selectbox(
                "Numérotation des parties",
                PART_NUMBERINGS,
                key="part_numbering",
                help="Le même choix sert au plan, aux titres du devoir et au diaporama.",
            )
        with sub_column:
            st.selectbox(
                "Numérotation des sous-parties",
                SUB_NUMBERINGS,
                key="sub_numbering",
                help="Comme une liste Word : 1.1, a. b. c., ou sans numéro.",
            )
        st.text_area(
            "Plan imposé",
            key="imposed_plan",
            max_chars=2000,
            height=140,
            placeholder="Clarification conceptuelle\n- La démocratie\n- La liberté\nProblématisation\nArguments",
            help=(
                "Facultatif. Un titre de partie par ligne, sans numéro. "
                "Une sous-partie commence par un tiret. "
                "Vide : le plan est choisi selon le thème."
            ),
        )
        st.checkbox(
            "Inclure les notes de l'orateur",
            key="include_speaker_notes",
            help=(
                "Ajoute aussi ces notes à côté du texte et dans le volet PowerPoint. "
                "Le document Word contient toujours une section Notes pour l'orateur."
            ),
        )
        st.checkbox(
            "Demander des sources récentes et fiables",
            key="recent_sources",
            help=(
                "Demande des références institutionnelles ou reconnues, "
                "de préférence de moins de cinq ans. Elles restent à vérifier."
            ),
        )
        st.checkbox(
            "Enregistrer une copie dans exports/",
            key="save_locally",
            help="Écrit aussi le fichier dans le dossier exports/ du projet.",
        )
        st.caption("Page de garde : laissez vide ce qui ne doit pas apparaître.")
        country_column, ministry_column = st.columns(2)
        with country_column:
            st.text_input("Pays ou institution", key="country", max_chars=120)
        with ministry_column:
            st.text_input("Tutelle ou ministère", key="ministry", max_chars=180)
        school_column, place_column = st.columns(2)
        with school_column:
            st.text_input("Établissement", key="establishment", max_chars=160)
        with place_column:
            st.text_input("Lieu", key="place", max_chars=80)
        subject_column, year_column = st.columns(2)
        with subject_column:
            st.text_input("Matière", key="subject", max_chars=80)
        with year_column:
            st.text_input(
                "Année",
                key="academic_year",
                max_chars=40,
                placeholder="2026-2027",
            )
        member_column, teacher_column = st.columns(2)
        with member_column:
            st.text_area(
                "Membres du groupe",
                key="group_members",
                max_chars=1000,
                height=120,
                help="Un nom par ligne.",
            )
        with teacher_column:
            st.text_input("Sous la direction de", key="supervisor", max_chars=120)
        st.text_area(
            "Contraintes ou consignes supplémentaires",
            key="extra_instructions",
            max_chars=2000,
            height=120,
        )
        return st.form_submit_button("Générer l'exposé", type="primary")


def _render_reset() -> None:
    st.button("Réinitialiser", on_click=_reset)


def _reset() -> None:
    for key, value in _form_defaults().items():
        st.session_state[key] = value
    _clear_result()


def _clear_result() -> None:
    for key in (
        RESULT_EXPOSE,
        RESULT_DOCX,
        RESULT_FILENAME,
        RESULT_PPTX,
        RESULT_PPTX_NAME,
        RESULT_SAVED,
    ):
        st.session_state.pop(key, None)


def _read_request() -> ExposeRequest | None:
    theme = str(st.session_state.theme).strip()
    if not theme:
        return None
    try:
        outline = parse_outline(str(st.session_state.imposed_plan))
    except OutlineError as exc:
        st.warning(str(exc))
        return None
    return ExposeRequest(
        theme=theme,
        audience=str(st.session_state.audience),
        duration_minutes=int(st.session_state.duration_minutes),
        page_count=int(st.session_state.page_count),
        language=str(st.session_state.language),
        extra_instructions=str(st.session_state.extra_instructions).strip(),
        detail_level=str(st.session_state.detail_level),
        include_speaker_notes=bool(st.session_state.include_speaker_notes),
        recent_sources=bool(st.session_state.recent_sources),
        outline=outline,
    )


def _generate(request: ExposeRequest) -> None:
    output_format = str(st.session_state.output_format)
    try:
        with st.spinner("Génération de votre exposé…"):
            expose = generate_expose(request)
            documents = _build_documents(request, expose, output_format)
    except ExpoPrestoError as exc:
        st.error(str(exc))
        return
    except Exception:
        logging.getLogger(__name__).exception("Erreur inattendue pendant la génération.")
        st.error(
            "La génération s'est interrompue de façon inattendue. "
            "Aucun fichier n'a été créé. Relancez l'exposé. "
            "Le détail technique reste dans le terminal."
        )
        return

    st.session_state[RESULT_EXPOSE] = expose.model_dump(by_alias=True)
    st.session_state[RESULT_DOCX] = documents["docx"]
    st.session_state[RESULT_FILENAME] = documents["docx_name"]
    st.session_state[RESULT_PPTX] = documents["pptx"]
    st.session_state[RESULT_PPTX_NAME] = documents["pptx_name"]
    st.session_state[RESULT_SAVED] = documents["saved"]
    for message in documents["warnings"]:
        st.error(message)


def _build_documents(
    request: ExposeRequest,
    expose: Expose,
    output_format: str,
) -> dict:
    want_word = output_format != POWERPOINT_FORMAT
    want_pptx = output_format != WORD_FORMAT
    docx_bytes = None
    pptx_bytes = None
    warnings: list[str] = []
    common = {
        "include_speaker_notes": request.include_speaker_notes,
        "audience": request.audience,
        "duration_minutes": request.duration_minutes,
    }
    part_numbering = str(st.session_state.part_numbering)
    sub_numbering = str(st.session_state.sub_numbering)
    if want_word:
        try:
            docx_bytes = generate_docx(
                expose,
                template_path=find_word_template(),
                subject=str(st.session_state.subject),
                group_members=_group_members(),
                supervisor=str(st.session_state.supervisor).strip(),
                cover_lines=[
                    str(st.session_state.country),
                    str(st.session_state.ministry),
                    str(st.session_state.establishment),
                    str(st.session_state.place),
                ],
                academic_year_label=str(st.session_state.academic_year),
                part_numbering=part_numbering,
                sub_numbering=sub_numbering,
                **common,
            )
        except ExportError as exc:
            warnings.append(str(exc))
    if want_pptx:
        try:
            pptx_bytes = generate_pptx(
                expose,
                part_numbering=part_numbering,
                **common,
            )
        except ExportError as exc:
            warnings.append(str(exc))
    if want_word and want_pptx and docx_bytes is None and pptx_bytes is None:
        raise ExportError(
            "Ni le document Word ni le diaporama n'ont pu être créés. "
            + " ".join(warnings)
        )
    if want_word and not want_pptx and docx_bytes is None:
        raise ExportError(warnings[0] if warnings else "Le document Word n'a pas pu être créé.")
    if want_pptx and not want_word and pptx_bytes is None:
        raise ExportError(warnings[0] if warnings else "Le diaporama n'a pas pu être créé.")

    docx_name = build_download_filename(expose.title, ".docx") if docx_bytes else None
    pptx_name = build_download_filename(expose.title, ".pptx") if pptx_bytes else None
    saved = _save_copies(
        bool(st.session_state.save_locally),
        docx_bytes,
        docx_name,
        pptx_bytes,
        pptx_name,
        warnings,
    )
    return {
        "docx": docx_bytes,
        "docx_name": docx_name,
        "pptx": pptx_bytes,
        "pptx_name": pptx_name,
        "saved": saved,
        "warnings": warnings,
    }


def _group_members() -> list[str]:
    raw = str(st.session_state.group_members)
    return [line.strip(" -•\t") for line in raw.splitlines() if line.strip(" -•\t")]


def _save_copies(
    enabled: bool,
    docx_bytes: bytes | None,
    docx_name: str | None,
    pptx_bytes: bytes | None,
    pptx_name: str | None,
    warnings: list[str],
) -> list[str]:
    if not enabled:
        return []
    saved = []
    for content, filename in ((docx_bytes, docx_name), (pptx_bytes, pptx_name)):
        if content is None or filename is None:
            continue
        try:
            path = save_local_copy(content, filename)
        except ExportError as exc:
            warnings.append(str(exc))
            continue
        saved.append(f"exports/{path.name}")
    return saved


def _render_result() -> None:
    payload = st.session_state.get(RESULT_EXPOSE)
    if not payload:
        return
    expose = Expose.model_validate(payload)
    st.success("Votre exposé est prêt.")
    st.header(expose.title)
    st.markdown(f"*{expose.subtitle}*")
    st.metric("Sections générées", len(expose.sections))
    minutes = estimate_speaking_minutes(expose, str(st.session_state.get("audience", "")))
    st.caption(f"Temps de parole estimé : environ {minutes} minutes.")
    st.subheader("Aperçu du plan")
    for index, section in enumerate(expose.sections, start=1):
        st.markdown(f"{index}. {section.title}")

    document = st.session_state.get(RESULT_DOCX)
    filename = st.session_state.get(RESULT_FILENAME)
    if document is not None and filename:
        st.download_button(
            label="Télécharger l'exposé (.docx)",
            data=document,
            file_name=filename,
            mime=DOCX_MIME,
            key="download_docx",
        )
    slideshow = st.session_state.get(RESULT_PPTX)
    slideshow_name = st.session_state.get(RESULT_PPTX_NAME)
    if slideshow is not None and slideshow_name:
        st.download_button(
            label="Télécharger le diaporama (.pptx)",
            data=slideshow,
            file_name=slideshow_name,
            mime=PPTX_MIME,
            key="download_pptx",
        )
    saved = st.session_state.get(RESULT_SAVED) or []
    for path in saved:
        st.success(f"Copie enregistrée : {path}")


if __name__ == "__main__":
    main()
