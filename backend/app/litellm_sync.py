"""Allinea modelli e chiavi di un'istanza LiteLLM a un elenco desiderato.

Ogni modulo che la usa ha un proprio prefisso: vengono letti, modificati ed
eliminati solo i modelli (`model_name`) e le chiavi (`key_alias`) che iniziano
con quel prefisso, così convivono con quelli inseriti da altri.
"""

import hashlib
import json
import logging
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime

import httpx

logger = logging.getLogger("blattaforma.litellm")

TIMEOUT = 20.0

LOG_PAGE_SIZE = 1000  # il massimo accettato da LiteLLM

# LiteLLM non restituisce mai la api_key di un modello: per accorgersi di una
# modifica si salva in model_info un'impronta dell'intera configurazione.
_FINGERPRINT_FIELD = "blattaforma_fingerprint"


@dataclass
class LiteLLMModel:
    id: str
    name: str
    params: dict
    info: dict = field(default_factory=dict)

    def fingerprint(self) -> str:
        data = json.dumps([self.name, self.params, self.info], sort_keys=True)
        return hashlib.sha256(data.encode()).hexdigest()


@dataclass
class LiteLLMKey:
    alias: str
    value: str
    models: list[str]

    @property
    def token(self) -> str:
        """L'hash con cui LiteLLM identifica la chiave."""
        return hashlib.sha256(self.value.encode()).hexdigest()


def litellm_key_value(value: str) -> str:
    """LiteLLM accetta solo chiavi che iniziano con "sk-"."""
    return value if value.startswith("sk-") else f"sk-{value}"


def client(url: str, api_key: str) -> httpx.Client:
    return httpx.Client(
        base_url=url.rstrip("/"), headers={"Authorization": f"Bearer {api_key}"}, timeout=TIMEOUT
    )


def _post(http: httpx.Client, path: str, payload: dict, what: str) -> bool:
    """Un elemento rifiutato non deve impedire di sincronizzare gli altri."""
    try:
        http.post(path, json=payload).raise_for_status()
    except httpx.HTTPStatusError as exc:
        # Il corpo dell'errore può contenere la chiave inviata: non va nei log.
        logger.error("LiteLLM: %s non riuscita (HTTP %s)", what, exc.response.status_code)
        return False
    logger.info("LiteLLM: %s", what)
    return True


def sync_models(http: httpx.Client, prefix: str, desired: list[LiteLLMModel]) -> bool:
    """True se LiteLLM è allineato, False se qualche modifica è stata rifiutata."""
    ok = True
    resp = http.get("/model/info")
    resp.raise_for_status()
    current = {
        m["model_info"]["id"]: m["model_info"].get(_FINGERPRINT_FIELD)
        for m in resp.json()["data"]
        # db_model: quelli definiti in config.yaml non si gestiscono via API.
        if m["model_name"].startswith(prefix) and m["model_info"].get("db_model")
    }
    wanted = {m.id: m for m in desired}

    for model_id, fingerprint in current.items():
        model = wanted.get(model_id)
        if model is not None and model.fingerprint() == fingerprint:
            del wanted[model_id]
        elif not _post(http, "/model/delete", {"id": model_id}, f"rimozione del modello {model_id}"):
            ok = False
            wanted.pop(model_id, None)

    for model in wanted.values():
        ok &= _post(
            http,
            "/model/new",
            {
                "model_name": model.name,
                "litellm_params": model.params,
                "model_info": {**model.info, "id": model.id, _FINGERPRINT_FIELD: model.fingerprint()},
            },
            f"aggiunta del modello {model.id}",
        )
    return ok


def _list_keys(http: httpx.Client, prefix: str) -> list[dict]:
    keys: list[dict] = []
    page = 1
    while True:
        resp = http.get("/key/list", params={"return_full_object": "true", "size": 100, "page": page})
        resp.raise_for_status()
        data = resp.json()
        keys += [k for k in data["keys"] if (k.get("key_alias") or "").startswith(prefix)]
        if page >= (data.get("total_pages") or 1):
            return keys
        page += 1


def sync_keys(http: httpx.Client, prefix: str, desired: list[LiteLLMKey]) -> bool:
    """Come sync_models."""
    ok = True
    wanted = {k.token: k for k in desired}

    # Prima le rimozioni: una chiave rigenerata riusa l'alias di quella vecchia.
    for current in _list_keys(http, prefix):
        token, alias = current["token"], current["key_alias"]
        key = wanted.pop(token, None)
        if key is None:
            ok &= _post(http, "/key/delete", {"keys": [token]}, f"rimozione della chiave {alias}")
        elif alias != key.alias or current.get("models") != key.models:
            ok &= _post(
                http,
                "/key/update",
                {"key": token, "key_alias": key.alias, "models": key.models},
                f"aggiornamento della chiave {key.alias}",
            )

    for key in wanted.values():
        ok &= _post(
            http,
            "/key/generate",
            {
                "key": key.value,
                "key_alias": key.alias,
                "models": key.models,
                # Solo chiamate ai modelli, nessuna API di gestione.
                "key_type": "llm_api",
            },
            f"aggiunta della chiave {key.alias}",
        )
    return ok


def request_log_pages(http: httpx.Client, start: datetime, end: datetime) -> Iterator[list[dict]]:
    """Le richieste iniziate tra start ed end (UTC), dalla più vecchia, una
    pagina alla volta. Comprende le chiavi di tutti: LiteLLM filtra solo per
    alias esatto."""
    page = 1
    while True:
        resp = http.get(
            "/spend/logs/v2",
            params={
                "start_date": start.strftime("%Y-%m-%d %H:%M:%S"),
                "end_date": end.strftime("%Y-%m-%d %H:%M:%S"),
                "sort_by": "startTime",
                "sort_order": "asc",
                "page": page,
                "page_size": LOG_PAGE_SIZE,
            },
        )
        resp.raise_for_status()
        rows = resp.json()["data"]
        if rows:
            yield rows
        # Il totale restituito può essere troncato: fa fede la pagina incompleta.
        if len(rows) < LOG_PAGE_SIZE:
            return
        page += 1
