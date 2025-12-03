# -*- coding: utf-8 -*-
"""
Google Haritalar'dan işletme bilgilerini çeken, bu bilgileri Excel'e kaydeden
ve isteğe bağlı olarak bu işletmelere WhatsApp üzerinden otomatik mesaj gönderen
bir otomasyon aracıdır.
"""
import time
import re
import os
import random
import pandas as pd
import pywhatkit
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    NoSuchElementException,
    StaleElementReferenceException,
)


def scroll_results(driver, scrollable_element_xpath):
    """Arama sonuçları panelinde aşağı kaydırarak daha fazla sonuç yükler."""
    try:
        scrollable_element = driver.find_element(By.XPATH, scrollable_element_xpath)
        last_height = driver.execute_script(
            "return arguments[0].scrollHeight", scrollable_element
        )

        for _ in range(5):  # Daha fazla sonuç için 5 kez kaydırmayı dene
            driver.execute_script(
                "arguments[0].scrollTop = arguments[0].scrollHeight", scrollable_element
            )
            time.sleep(2)
            new_height = driver.execute_script(
                "return arguments[0].scrollHeight", scrollable_element
            )
            if new_height == last_height:
                break
            last_height = new_height
    except NoSuchElementException:
        print("Kaydırılacak sonuç paneli bulunamadı.")


def clean_phone_number(phone):
    """Telefon numarasındaki istenmeyen karakterleri temizler."""
    if phone:
        cleaned_phone = re.sub(r"[^\d\+]", "", phone).strip()
        return cleaned_phone
    return "N/A"


def scrape_google_maps(keyword, location, max_results=20):
    """Google Haritalar'dan işletme adı ve telefon numarası bilgilerini çeker."""
    print("\nGoogle Haritalar'dan veri çekme işlemi başlatılıyor...")
    chrome_options = Options()
    chrome_options.add_argument("--headless")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
    )
    chrome_options.add_argument("lang=en-US")

    driver = webdriver.Chrome(options=chrome_options)
    wait = WebDriverWait(driver, 15)

    try:
        driver.get("https://www.google.com/maps")
        search_box = wait.until(EC.element_to_be_clickable((By.ID, "searchboxinput")))
        search_query = f"{keyword} in {location}"
        search_box.send_keys(search_query)
        search_box.send_keys(Keys.ENTER)

        results_panel_xpath = (
            "//div[contains(@aria-label, 'Results for') or contains(@aria-label, 'Sonuçlar')]"
        )
        wait.until(EC.presence_of_element_located((By.XPATH, results_panel_xpath)))
        scroll_results(driver, results_panel_xpath)
    except TimeoutException:
        print("Arama sonuçları yüklenemedi veya arama kutusu bulunamadı.")
        driver.quit()
        return []

    results = []
    processed_names = set()
    i = 0
    while len(results) < max_results:
        try:
            business_elements = driver.find_elements(
                By.CSS_SELECTOR, "div[role='article']"
            )
            if i >= len(business_elements):
                print("Tüm sonuçlar işlendi.")
                break

            element = business_elements[i]
            name = element.get_attribute("aria-label")

            if not name or name in processed_names:
                i += 1
                continue

            processed_names.add(name)
            wait.until(EC.element_to_be_clickable(element)).click()
            time.sleep(3)

            phone = "N/A"
            phone_selectors = [
                "button[data-item-id^='phone']",
                "//div[contains(@aria-label, 'Phone:')]",
                "//span[contains(text(),'+')]",
            ]
            for selector in phone_selectors:
                try:
                    phone_element = (
                        driver.find_element(By.XPATH, selector)
                        if "//" in selector
                        else driver.find_element(By.CSS_SELECTOR, selector)
                    )
                    phone = clean_phone_number(phone_element.text)
                    if phone != "N/A":
                        break
                except NoSuchElementException:
                    continue

            print(f"Bulundu: {name} - Telefon: {phone}")
            results.append({"name": name, "phone": phone})

        except StaleElementReferenceException:
            print("Stale element hatası yakalandı, yeniden deneniyor...")
            continue
        except Exception as e:
            print(f"Bir işletme işlenirken hata oluştu: {e}")
        i += 1

    driver.quit()
    return results


def send_whatsapp_message(phone_number, message, image_path=None):
    """Belirtilen numaraya WhatsApp mesajı ve isteğe bağlı olarak fotoğraf gönderir."""
    try:
        if image_path:
            pywhatkit.sendwhats_image(phone_number, image_path, message, 15, True, 5)
        else:
            pywhatkit.sendwhatmsg_instantly(phone_number, message, 15, True, 5)

        print(f"{phone_number} numarasına mesaj başarıyla gönderildi.")
        time.sleep(random.randint(10, 20))  # Ban riskini azaltmak için bekle
        return "Gönderildi"
    except Exception as e:
        print(f"{phone_number} numarasına mesaj gönderilemedi: {e}")
        return f"Hata: {e}"


def run_scraper():
    """Kullanıcıdan bilgi alarak veri çekme işlemini başlatır."""
    keyword = input("Aranacak anahtar kelime (ör: restoran): ")
    location = input("Arama yapılacak konum (ör: istanbul): ")
    try:
        max_results = int(input("Maksimum kaç sonuç çekilsin?: "))
    except ValueError:
        print("Geçersiz sayı. Varsayılan olarak 20 sonuç getirilecek.")
        max_results = 20

    business_data = scrape_google_maps(keyword, location, max_results)
    if business_data:
        df = pd.DataFrame(business_data)
        df.to_excel("isletmeler.xlsx", index=False)
        print(
            f"\nVeriler 'isletmeler.xlsx' dosyasına kaydedildi. Toplam {len(business_data)} işletme bulundu."
        )
    else:
        print("İşletme bilgisi bulunamadı.")


def run_whatsapp_sender():
    """Excel dosyasından veri okuyarak WhatsApp mesajı gönderir."""
    try:
        df = pd.read_excel("isletmeler.xlsx", dtype={"phone": str})
        message = input("Gönderilecek WhatsApp mesajını yazın: ")
        image_path_input = input(
            "Gönderilecek bir fotoğraf var mı? (Dosya yolunu yazın veya boş bırakmak için Enter'a basın): "
        )
        image_path = image_path_input if image_path_input and os.path.exists(image_path_input) else None

        df_to_send = df[
            (df["phone"] != "N/A") & (df.get("whatsapp_status") != "Gönderildi")
        ]
        print(f"\nToplam {len(df_to_send)} numaraya mesaj gönderilecek...")

        statuses = []
        for _, row in df_to_send.iterrows():
            phone_number = str(row["phone"])
            if not phone_number.startswith("+"):
                phone_number = "+90" + phone_number.lstrip("0")

            status = send_whatsapp_message(phone_number, message, image_path)
            statuses.append(status)

        df.loc[df_to_send.index, "whatsapp_status"] = statuses
        df.to_excel("isletmeler_rapor.xlsx", index=False)
        print("\nWhatsApp gönderim raporu 'isletmeler_rapor.xlsx' olarak kaydedildi.")

    except FileNotFoundError:
        print(
            "\n'isletmeler.xlsx' dosyası bulunamadı. Lütfen önce veri çekme işlemi yapın."
        )
    except Exception as e:
        print(f"\nMesaj gönderme sırasında bir hata oluştu: {e}")


def main():
    """Ana menüyü çalıştırır."""
    print("\n--- Google Haritalar & WhatsApp Otomasyon Aracı ---")
    while True:
        print("\nYapmak istediğiniz işlemi seçin:")
        print("1: Google Haritalar'dan veri çek")
        print("2: WhatsApp mesajı gönder (Excel'den)")
        print("3: Hem veri çek hem de mesaj gönder")
        print("4: Çıkış")
        choice = input("Seçiminiz (1/2/3/4): ")

        if choice == "1":
            run_scraper()
        elif choice == "2":
            run_whatsapp_sender()
        elif choice == "3":
            run_scraper()
            run_whatsapp_sender()
        elif choice == "4":
            print("Programdan çıkılıyor.")
            break
        else:
            print("Geçersiz seçim. Lütfen tekrar deneyin.")


if __name__ == "__main__":
    # xvfb gibi bir sanal ekran yöneticisi kullanılıyorsa DISPLAY ayarı gerekebilir.
    # Eğer komut xvfb-run ile çalıştırılıyorsa bu satıra gerek yoktur.
    if "DISPLAY" not in os.environ:
        os.environ["DISPLAY"] = ":0"
    main()
