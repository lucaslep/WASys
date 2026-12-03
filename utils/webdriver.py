import logging
import os
from pathlib import Path
from subprocess import CREATE_NO_WINDOW

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service as ChromeService
from webdriver_manager.chrome import ChromeDriverManager
from webdriver_manager.core.os_manager import OperationSystemManager

from config.globals import get_app_dir
from config.settings import settings
from exceptions import DriverInitException
from utils.chrome_version import find_chrome, read_executable_version
from utils.helpers import Helpers

logger = logging.getLogger("main")


class ChromeVersionManager(OperationSystemManager):
    def __init__(self, chrome_version: str):
        super().__init__()
        self.chrome_version = chrome_version

    def get_browser_version_from_os(self, browser_type=None):
        return self.chrome_version


def start_webdriver(visible: bool | None = None):
    if visible is None:
        visible = settings.browser_visible

    logger.info(f"Iniciando WebDriver (Configuração Visível: {visible})")

    try:
        chrome_path = find_chrome()
        chrome_version = read_executable_version(chrome_path)
        logger.info("Chrome %s detectado em %s", chrome_version, chrome_path)
        driver_path = install_webdriver(chrome_version)

        Helpers.kill_process("chromedriver.exe")
        Helpers.kill_process("chrome.exe")
        lock_file = Path(get_app_dir()) / "user_data" / "DevToolsActivePort"
        try:
            lock_file.unlink(missing_ok=True)
        except OSError as error:
            logger.debug("Falha ao remover %s: %s", lock_file, error)

        chrome_service = ChromeService(
            executable_path=str(driver_path),
            popen_kw={"creation_flags": CREATE_NO_WINDOW},
        )
        options = get_chrome_options(visible)
        options.binary_location = str(chrome_path)

        driver = webdriver.Chrome(service=chrome_service, options=options)

        driver.set_page_load_timeout(30)

        # Remove webdriver flag
        driver.execute_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )

        return driver

    except Exception as e:
        logger.error(f"Erro ao inicializar o WebDriver: {e}")
        raise DriverInitException(str(e)) from e


def get_chrome_options(visible: bool):
    options = Options()
    user_data_dir = os.path.join(get_app_dir(), "user_data")

    # Mantém sessão do WhatsApp
    options.add_argument(rf"--user-data-dir={user_data_dir}")
    options.unhandled_prompt_behavior = "accept"

    if visible:
        options.add_argument("--start-maximized")
    else:
        # Força o modo headless para garantir que não apareça
        options.add_argument("--headless=new")
        options.add_argument("--window-size=1920,1080")
        # Posição negativa como redundância
        options.add_argument("--window-position=-32000,-32000")

    # Anti-detecção
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)
    options.add_argument("--disable-blink-features=AutomationControlled")

    options.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
    )

    # Performance e Estabilidade
    options.add_argument("--disable-infobars")
    options.add_argument("--disable-extensions")
    options.add_argument("--disable-gpu")
    options.add_argument("--log-level=3")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--no-sandbox")
    options.add_argument("--remote-debugging-port=9222")

    return options


def install_webdriver(chrome_version: str) -> Path:
    configured_driver = os.environ.get("SE_CHROMEDRIVER")
    if configured_driver:
        driver_path = Path(configured_driver).resolve()
    else:
        version_manager = ChromeVersionManager(chrome_version)
        manager = ChromeDriverManager(os_system_manager=version_manager)
        try:
            driver_path = Path(manager.install())
        except Exception as error:
            raise RuntimeError(
                f"Não foi possível obter um ChromeDriver para o Chrome {chrome_version}. "
                f"Detalhes: {error}"
            ) from error
        if driver_path.suffix.lower() != ".exe":
            driver_path = driver_path.with_name("chromedriver.exe")

    driver_version = read_executable_version(driver_path)
    chrome_parts = chrome_version.split(".")
    # Chrome for Testing permite usar o driver do mesmo marco quando o build não existe.
    prefix_length = 1 if int(chrome_parts[0]) >= 115 else 3
    if driver_version.split(".")[:prefix_length] != chrome_parts[:prefix_length]:
        raise ValueError(
            f"ChromeDriver {driver_version} incompatível com o Chrome {chrome_version}: "
            f"{driver_path}"
        )

    logger.info("ChromeDriver %s selecionado em %s", driver_version, driver_path)
    return driver_path
