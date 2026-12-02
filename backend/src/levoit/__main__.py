import logging

import uvicorn

from .app import create_app
from .config import Config
from .service import PurifierService
from .vesync import PurifierCloud

LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"
# Open event streams never finish, so shutdown closes them after this long.
GRACEFUL_SHUTDOWN_SECONDS = 3


def main() -> None:
    logging.basicConfig(level=logging.INFO, format=LOG_FORMAT)
    # pyvesync logs request details. Its failures surface through this app's logs.
    logging.getLogger("pyvesync").setLevel(logging.CRITICAL)
    config = Config.from_env()
    config.prepare_data_dir()
    service = PurifierService(PurifierCloud(config.time_zone), config.token_file)
    logging.getLogger(__name__).info("Serving on http://%s:%d", config.host, config.port)
    uvicorn.run(
        create_app(service),
        host=config.host,
        port=config.port,
        log_config=None,
        timeout_graceful_shutdown=GRACEFUL_SHUTDOWN_SECONDS,
    )


if __name__ == "__main__":
    main()
