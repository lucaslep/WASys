import logging
import time

from selenium.common.exceptions import (
    StaleElementReferenceException,
    TimeoutException,
)
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

from exceptions.whatsapp_exceptions import WhatsAppLoginTimeoutException
from pages.base_page import BasePage
from utils import Helpers, update_whatsapp_waiting_qrcode

logger = logging.getLogger("main")


class WhatsappPage(BasePage):
    _LOAD_TIMEOUT = 60
    _POLL_INTERVAL = 0.5

    def __init__(self, driver):
        super().__init__(driver)

        if "web.whatsapp.com" not in self.driver.current_url:
            self.driver.get("https://web.whatsapp.com/")

    def login(self):
        wait = WebDriverWait(
            self.driver,
            self._LOAD_TIMEOUT,
            poll_frequency=self._POLL_INTERVAL,
            ignored_exceptions=(StaleElementReferenceException,),
        )
        last_qr_token = None

        try:
            while True:
                state = wait.until(
                    lambda _: self.is_logged() or self._get_qr_token()
                )
                if state is True:
                    return

                if state != last_qr_token:
                    if last_qr_token is None:
                        update_whatsapp_waiting_qrcode("S")
                    last_qr_token = state

                    Helpers.clear_terminal()
                    logger.info("Leia o QR Code para conectar o WhatsApp.")
                    Helpers.gen_qrcode_from_string(state).print_ascii()
                    print()
                    logger.info("Aguardando o painel de conversas...")

                time.sleep(self._POLL_INTERVAL)
        except TimeoutException as error:
            message = "Tempo limite para carregar o QR Code ou as conversas."
            if last_qr_token is not None:
                message = "As conversas não carregaram após exibir o QR Code."
            raise WhatsAppLoginTimeoutException(message) from error
        finally:
            update_whatsapp_waiting_qrcode("N")

    def is_logged(self) -> bool:
        return bool(self.driver.find_elements(By.ID, "side"))

    def _get_qr_token(self):
        elements = self.driver.find_elements(By.CSS_SELECTOR, "[data-ref]")
        for element in elements:
            token = element.get_attribute("data-ref")
            if token:
                return token
        return None
