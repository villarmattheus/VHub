"""Contrato único entre qualquer serviço de música e a Ilha Flutuante 1:1."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
from typing import Any


@dataclass
class TrackState:
    provider: str = "default"
    connected: bool = False
    is_playing: bool = False
    title: str = "Nenhuma faixa ativa"
    artist: str = "Abra um serviço de música"
    cover_url: str = ""
    cover_data: str = ""
    elapsed: int = 0
    duration: int = 0
    shuffle_mode: str = "off"   # "off" | "normal" | "smart"
    repeat_mode: str = "off"    # "off" | "context" | "track"
    is_liked: bool = False
    is_disliked: bool = False
    like_count: str = ""
    is_muted: bool = False
    volume: int = 75
    can_prev: bool = True
    can_next: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class BaseMusicProvider(ABC):
    """Interface padrão que Spotify, YouTube Music, Deezer, Amazon e Apple devem seguir."""

    provider_id: str = "default"
    display_name: str = "VHub"

    @abstractmethod
    def open_or_focus(self, on_closed_callback: Any = None) -> dict[str, Any]:
        """Abre a janela do Web Player ou traz para frente se já estiver aberta."""

    @abstractmethod
    def close(self) -> None:
        """Fecha a janela do Web Player com segurança."""

    @abstractmethod
    def is_open(self) -> bool:
        """Retorna True se a janela do provedor estiver ativa."""

    @abstractmethod
    def read_state(self) -> TrackState | None:
        """Lê o estado atual da reprodução do Web Player."""

    @abstractmethod
    def play_pause(self) -> bool:
        """Alterna entre tocar e pausar."""

    @abstractmethod
    def pause_only(self) -> bool:
        """Garante pausa (regra de exclusividade)."""

    @abstractmethod
    def next_track(self) -> bool:
        """Avança para a próxima faixa."""

    @abstractmethod
    def prev_track(self) -> bool:
        """Volta para a faixa anterior."""

    @abstractmethod
    def toggle_shuffle(self) -> bool:
        """Alterna o modo aleatório."""

    @abstractmethod
    def toggle_repeat(self) -> bool:
        """Alterna o modo de repetição."""

    @abstractmethod
    def toggle_like(self) -> bool:
        """Adiciona ou remove a faixa das Músicas Curtidas."""

    def toggle_dislike(self) -> bool:
        """Alterna dislike (opcional — ex.: YouTube Music)."""
        return False

    @abstractmethod
    def toggle_mute(self) -> bool:
        """Alterna entre mudo e com som no Web Player."""

    @abstractmethod
    def seek_ratio(self, ratio: float) -> bool:
        """Move a barra de progresso para a fração (0.0 a 1.0)."""

    @abstractmethod
    def set_volume(self, volume: int) -> bool:
        """Ajusta o volume (0 a 100)."""
