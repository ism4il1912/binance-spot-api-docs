# -*- coding: utf-8 -*-
"""
GOOGLE HARİTALAR VERİ ÇEKME VE WHATSAPP OTOMASYON ARACI

Bu araç, Google Haritalar üzerinden belirlenen bir anahtar kelime ve konum için
işletme verilerini (isim, telefon, adres, web sitesi, puan, yorum sayısı) çeker
ve bu verileri 'isletmeler.xlsx' adında bir Excel dosyasına kaydeder.

Ayrıca, bu Excel dosyasındaki telefon numaralarına, kişiselleştirilebilir
mesaj şablonları kullanarak otomatik WhatsApp mesajları gönderir.

ÖNEMLİ KULLANIM NOTLARI:
1.  WhatsApp Mesaj Gönderimi:
    - Bu özelliği ilk kez çalıştırdığınızda, sistemde bir tarayıcı penceresi açılacak
      ve WhatsApp Web'e giriş yapmanız istenecektir. Telefonunuzdaki WhatsApp
      uygulaması ile ekrandaki QR kodu taramanız gerekmektedir.
    - Giriş yaptıktan sonra oturumunuz 'whatsapp_session' adlı bir klasöre
      kaydedilecektir. Bu sayede, programı sonraki çalıştırmalarınızda tekrar
      QR kod okutmanıza gerek kalmaz.
    - Mesaj gönderme işlemi, görünür bir tarayıcı penceresi gerektirir.
      Bu nedenle 'headless' modda çalışmaz.

2.  Çalıştırma (Linux için önerilen):
    - Gerekli tüm kütüphaneleri `pip install -r requirements.txt` komutu ile yükleyin.
    - Programı `python3 app.py` komutu ile çalıştırın.
    - Eğer 'DISPLAY' hatası alırsanız:
      - `sudo apt-get install xvfb` komutu ile sanal ekran kurun.
      - `xvfb-run python3 app.py` komutu ile çalıştırın.
"""
import time
import re
import os
import random
import pandas as pd
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from urllib.parse import quote
from selenium.common.exceptions import (
    TimeoutException,
    NoSuchElementException,
    StaleElementReferenceException,
)

# --- (Diğer fonksiyonlar burada, değişiklik yok) ---
def scroll_results(driver, scrollable_element_xpath):
    """Arama sonuçları panelinde aşağı kaydırarak daha fazla sonuç yükler."""
    try:
        scrollable_element = driver.find_element(By.XPATH, scrollable_element_xpath)
        last_height = driver.execute_script(
            "return arguments[0].scrollHeight", scrollable_element
        )

        for _ in range(5):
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
    """Google Haritalar'dan detaylı işletme bilgilerini çeker."""
    print("\nGoogle Haritalar'dan detaylı veri çekme işlemi başlatılıyor...")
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
            time.sleep(4)

            phone, address, website, rating, reviews_count = "N/A", "N/A", "N/A", "N/A", "N/A"

            try:
                rating_element = driver.find_element(By.CSS_SELECTOR, "div.F7nice ")
                rating_text = rating_element.text.split()
                if rating_text:
                    rating = rating_text[0]
                    reviews_count = rating_text[1].strip('()')
            except NoSuchElementException:
                pass

            detail_elements = driver.find_elements(By.CSS_SELECTOR, "button.CsEnBe")
            for detail in detail_elements:
                aria_label = detail.get_attribute('aria-label')
                if aria_label:
                    if 'Phone:' in aria_label:
                        phone = clean_phone_number(aria_label.split('Phone:')[1])
                    elif 'Address:' in aria_label:
                        address = aria_label.split('Address:')[1].strip()
                    elif 'Website:' in aria_label:
                        website = aria_label.split('Website:')[1].strip()

            print(f"Bulundu: {name} | Puan: {rating} ({reviews_count} yorum) | Telefon: {phone}")
            results.append({
                "name": name,
                "phone": phone,
                "address": address,
                "website": website,
                "rating": rating,
                "reviews_count": reviews_count
            })

        except StaleElementReferenceException:
            print("Stale element hatası yakalandı, yeniden deneniyor...")
            continue
        except Exception as e:
            print(f"Bir işletme işlenirken hata oluştu: {e}")
        i += 1

    driver.quit()
    return results


def send_whatsapp_messages_with_session(driver, phone_number, message):
    """Mevcut Selenium driver'ı kullanarak WhatsApp mesajı gönderir."""
    try:
        encoded_message = quote(message)
        url = f"https://web.whatsapp.com/send?phone={phone_number}&text={encoded_message}"
        driver.get(url)

        send_button_xpath = "//button[@aria-label='Send'] | //button[@data-testid='send']"
        wait = WebDriverWait(driver, 40)
        send_button = wait.until(EC.element_to_be_clickable((By.XPATH, send_button_xpath)))

        time.sleep(2)
        send_button.click()
        print(f"{phone_number} numarasına mesaj gönderildi: '{message[:30]}...'")
        time.sleep(random.randint(5, 10))
        return "Gönderildi"
    except TimeoutException:
        print(f"{phone_number} numarasına mesaj gönderilemedi. Gönder butonu bulunamadı veya sayfa yüklenmedi.")
        return "Hata: Timeout"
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
    """Excel'den okuma yapar ve kişiselleştirilmiş WhatsApp mesajı gönderir."""
    session_path = os.path.join(os.getcwd(), "whatsapp_session")
    chrome_options = Options()
    chrome_options.add_argument(f"user-data-dir={session_path}")
    chrome_options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36")

    driver = webdriver.Chrome(options=chrome_options)

    try:
        driver.get("https://web.whatsapp.com/")
        print("\nWhatsApp Web açılıyor... Lütfen bekleyin.")
        print("Eğer ilk kez çalıştırıyorsanız, birazdan görünecek olan QR kodu telefonunuzla taramanız gerekecektir.")
        input("Tarayıcıda WhatsApp ana ekranı açıldığında (sohbet listesi göründüğünde) devam etmek için Enter'a basın...")

        df = pd.read_excel("isletmeler.xlsx", dtype=str).fillna('N/A')

        print("\n--- Mesaj Kişiselleştirme ---")
        print("Mesajınızda aşağıdaki yer tutucuları kullanabilirsiniz:")
        print("{isim}, {adres}, {website}, {puan}, {yorum_sayisi}")
        message_template = input("Gönderilecek WhatsApp mesaj şablonunu yazın: ")

        df_to_send = df[
            (df["phone"] != "N/A") & (df.get("whatsapp_status") != "Gönderildi")
        ]
        print(f"\nToplam {len(df_to_send)} numaraya mesaj gönderilecek...")

        statuses = []
        for index, row in df_to_send.iterrows():
            personalized_message = message_template.format(
                isim=row.get('name', 'N/A'),
                adres=row.get('address', 'N/A'),
                website=row.get('website', 'N/A'),
                puan=row.get('rating', 'N/A'),
                yorum_sayisi=row.get('reviews_count', 'N/A')
            )

            phone_number = str(row["phone"])
            if not phone_number.startswith("+"):
                phone_number = "+90" + phone_number.lstrip("0")

            status = send_whatsapp_messages_with_session(driver, phone_number, personalized_message)
            statuses.append(status)

        df.loc[df_to_send.index, "whatsapp_status"] = statuses
        df.to_excel("isletmeler_rapor.xlsx", index=False)
        print("\nWhatsApp gönderim raporu 'isletmeler_rapor.xlsx' olarak kaydedildi.")

    except FileNotFoundError:
        print("\n'isletmeler.xlsx' dosyası bulunamadı. Lütfen önce veri çekme işlemi yapın.")
    except Exception as e:
        print(f"\nMesaj gönderme sırasında bir hata oluştu: {e}")
    finally:
        print("WhatsApp sürücüsü kapatılıyor.")
        driver.quit()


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
    main()
