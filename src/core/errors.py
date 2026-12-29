class InvalidCaptionError(ValueError):
    """Legenda ou grupo inválido. A mensagem é mostrada ao usuário."""


class PhotoDownloadError(Exception):
    pass


class WorkoutTrackerError(Exception):
    def __init__(self, step: str, status: int | None = None, detail: str = "", uncertain: bool = False):
        super().__init__(f"{step}: HTTP {status}" if status else f"{step}: falha de rede")
        self.step = step
        self.status = status
        self.detail = detail
        self.uncertain = uncertain  # True: o check-in pode ter sido criado mesmo assim
