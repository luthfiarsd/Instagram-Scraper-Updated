from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoSuchElementException, TimeoutException
import time
import pandas as pd
import re

driver = webdriver.Chrome()
wait = WebDriverWait(driver, 15)

# Login ke Instagram
driver.get("https://www.instagram.com/accounts/login/")
time.sleep(3)
print("Menunggu halaman login...")

username_input = wait.until(EC.presence_of_element_located((By.NAME, "username")))
password_input = driver.find_element(By.NAME, "password")
username_input.send_keys("gyalwithbigbunda")
password_input.send_keys("iwantgyalwithbigbunda")
password_input.send_keys(Keys.RETURN)
time.sleep(10)

# Buka post target
post_url = "https://www.instagram.com/p/DQ1jM7pkoGd/"
driver.get(post_url)
time.sleep(5)

# Tunggu section komentar muncul - mencoba beberapa selector
comment_section = None
selectors = [
    (By.CSS_SELECTOR, "div.x5yr21d.xw2csxc.x1odjw0f.x1n2onr6"),
    (
        By.XPATH,
        "/html/body/div[1]/div/div/div[2]/div/div/div[1]/div[1]/div[1]/section/main/div/div[1]/div/div[2]/div/div[2]",
    ),
]

for i, selector in enumerate(selectors, 1):
    try:
        print(f"Mencoba selector #{i}...")
        comment_section = wait.until(EC.presence_of_element_located(selector))
        print(f"✓ Comment section ditemukan dengan selector #{i}!")
        break
    except TimeoutException:
        print(f"✗ Selector #{i} gagal")
        continue

if comment_section is None:
    print("ERROR: Comment section tidak ditemukan dengan semua selector!")
    print("Kemungkinan: Post tidak ada/private, atau struktur HTML berubah")
    driver.save_screenshot("error_screenshot.png")
    driver.quit()
    exit()

# Pastikan element dapat di-scroll
print("Memastikan comment section dapat di-scroll...")
driver.execute_script(
    """
    arguments[0].style.overflow = 'auto';
    arguments[0].style.overflowY = 'scroll';
""",
    comment_section,
)


# Fungsi untuk cek apakah loader (progressbar) masih muncul
def is_loader_visible():
    try:
        loader = driver.find_element(By.CSS_SELECTOR, "div[role='progressbar']")
        return loader.is_displayed()
    except NoSuchElementException:
        return False


# Fungsi untuk tunggu loader selesai
def wait_for_loader_to_disappear(timeout=10):
    try:
        WebDriverWait(driver, timeout).until_not(
            EC.presence_of_element_located((By.CSS_SELECTOR, "div[role='progressbar']"))
        )
        return True
    except TimeoutException:
        print("Warning: Loader timeout")
        return False


# Scroll comment section dengan lazy load
print("Memulai scroll lazy-load untuk memuat semua komentar...")

# Inisialisasi tinggi awal
initial_height = driver.execute_script(
    "return arguments[0].scrollHeight", comment_section
)
previous_height = initial_height
print(f"Tinggi awal comment section: {initial_height}px")

scroll_attempts = 0
max_scroll_attempts = 250  # Batas maksimal scroll
no_change_count = 0  # Counter untuk deteksi jika tidak ada perubahan

while scroll_attempts < max_scroll_attempts:
    # Dapatkan tinggi saat ini sebelum scroll
    current_height = driver.execute_script(
        "return arguments[0].scrollHeight", comment_section
    )

    # Scroll ke bawah comment section menggunakan scrollTop
    driver.execute_script(
        "arguments[0].scrollTop = arguments[0].scrollHeight", comment_section
    )

    # Alternatif: scroll dengan scrollIntoView untuk element terakhir
    try:
        last_comment = comment_section.find_elements(By.TAG_NAME, "span")
        if last_comment:
            driver.execute_script(
                "arguments[0].scrollIntoView({behavior: 'smooth', block: 'end'});",
                last_comment[-1],
            )
    except:
        pass

    scroll_attempts += 1
    print(f"Scroll ke-{scroll_attempts} (Height: {current_height})", end="")

    # Tunggu lebih lama untuk memberi waktu lazy load
    time.sleep(2.5)

    # Cek tinggi setelah scroll & delay
    new_height = driver.execute_script(
        "return arguments[0].scrollHeight", comment_section
    )

    if new_height == previous_height:
        no_change_count += 1
        print(f" → Tidak ada perubahan ({no_change_count}/5)")

        # Jika 5x berturut-turut tidak ada perubahan, anggap sudah selesai
        if no_change_count >= 5:
            print("✓ Scroll selesai: Tidak ada komentar baru yang dimuat.")
            break
    else:
        print(f" → Bertambah menjadi {new_height} (+{new_height - previous_height})")
        no_change_count = 0  # Reset counter jika ada perubahan
        previous_height = new_height

# Ambil komentar dengan struktur Username, Comment, dan Likes
print("\nMengambil komentar dari container...")
comments_data = []

try:
    # Cari container komentar yang spesifik (div/div[2] dari comment_section)
    comment_container_xpath = "/html/body/div[1]/div/div/div[2]/div/div/div[1]/div[1]/div[1]/section/main/div/div[1]/div/div[2]/div/div[2]/div/div[2]"
    comment_container = driver.find_element(By.XPATH, comment_container_xpath)

    # Ambil semua div anak langsung dari comment_container (div[1], div[2], dst)
    comment_divs = comment_container.find_elements(By.XPATH, "./div")
    print(f"Ditemukan {len(comment_divs)} div komentar")

    for idx, comment_div in enumerate(comment_divs, 1):
        try:
            # Cari elemen username (biasanya dalam tag <a> atau <h3>)
            username = ""
            try:
                # Username biasanya ada di dalam link <a> dengan href yang mengarah ke profil
                username_links = comment_div.find_elements(By.XPATH, ".//a[@href]")
                for link in username_links:
                    href = link.get_attribute("href")
                    # Username link biasanya berbentuk /username/ bukan /p/xxx/ atau /explore/
                    if (
                        href
                        and "/" in href
                        and not "/p/" in href
                        and not "/explore/" in href
                    ):
                        potential_username = link.text.strip()
                        if potential_username and len(potential_username) > 0:
                            # Pastikan bukan waktu (1d, 2h, etc)
                            if not re.match(r"^\d+[hdwmsy]$", potential_username):
                                username = potential_username
                                break
            except:
                pass

            # Cari teks komentar
            comment_text = ""
            try:
                # Cari span yang berisi teks komentar
                # Komentar biasanya ada setelah username dalam struktur span
                all_text_elements = comment_div.find_elements(By.XPATH, ".//span")

                skip_texts = [
                    "view replies",
                    "reply",
                    "like",
                    "translate",
                    "see translation",
                    "ago",
                    "view all",
                ]

                for span in all_text_elements:
                    text = span.text.strip()

                    # Skip jika kosong atau terlalu pendek
                    if not text or len(text) <= 1:
                        continue

                    # Skip jika sama dengan username
                    if text == username:
                        continue

                    # Skip waktu relatif (1d, 2h, 3w, dll)
                    if re.match(r"^\d+[hdwmsy]$", text):
                        continue

                    # Skip metadata
                    if text.lower() in skip_texts:
                        continue

                    # Skip jika berisi "likes" atau "like"
                    if re.search(r"\d+\s*(like|likes)", text.lower()):
                        continue

                    # Skip jika mengandung "view all"
                    if "view all" in text.lower():
                        continue

                    # Jika lolos semua filter, ini kemungkinan adalah komentar
                    comment_text = text
                    break

            except:
                pass

            # Cari jumlah likes
            likes = 0
            try:
                # Cari button atau span yang berisi informasi likes
                like_elements = comment_div.find_elements(
                    By.XPATH, ".//button//span | .//span"
                )
                for elem in like_elements:
                    text = elem.text.strip()
                    if "like" in text.lower():
                        # Extract angka dari text seperti "28 likes" atau "1 like"
                        match = re.search(r"(\d+)\s*like", text.lower())
                        if match:
                            likes = int(match.group(1))
                            break
            except:
                pass

            # Tambahkan ke list jika username dan comment ada
            if username and comment_text:
                comments_data.append(
                    {"Username": username, "Comment": comment_text, "Likes": likes}
                )

        except Exception as e:
            continue

    print(f"✓ Ditemukan {len(comments_data)} komentar")

except Exception as e:
    print(f"Error saat mengambil komentar: {e}")
    import traceback

    traceback.print_exc()

print(f"\nPreview {min(5, len(comments_data))} komentar pertama:")
for i, c in enumerate(comments_data[:5], 1):
    print(
        f"{i}. Username: {c['Username']}, Comment: {c['Comment'][:50]}, Likes: {c['Likes']}"
    )

# Simpan ke Excel
comments_df = pd.DataFrame(comments_data)
comments_df.to_excel("instagram_comments.xlsx", index=False)
print(f"\n✓ {len(comments_data)} komentar berhasil disimpan ke instagram_comments.xlsx")

driver.quit()
