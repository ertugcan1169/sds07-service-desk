# SDS07 Service Desk

**SDS07 Service Desk**, kurum içi destek taleplerini (ticket), değişiklik yönetimini (Change Management), Hizmet Seviyesi Anlaşmalarını (SLA) ve kalite güvence süreçlerini tek bir çatı altında toplayan **Django** tabanlı bir BT Hizmet Yönetimi (ITSM) ve Servis Masası uygulamasıdır.

---

## 🚀 Özellikler

### 1. Talep ve Değişiklik Yönetimi (`tickets`)
* **Destek Talepleri (Tickets):** Talep oluşturma, güncelleme, kategori bazlı yönlendirme, yorum ekleme ve dosya eki yükleme.
* **Değişiklik Talepleri (Change Requests):** Sistem değişikliklerinin kayıt altına alınması, incelenmesi ve onay süreçlerinin takibi.
* **Kategori & Prosedür Eşleşmesi:** Kategorilere özel prosedür kodları tanımlama.
* **Denetim Kaydı (Audit Log):** Sistem üzerinde gerçekleşen tüm kritik işlemlerin ve durum değişikliklerinin izlenebilir kaydı.

### 2. Hizmet Seviyesi Anlaşmaları (`sla`)
* **SLA Politikaları:** Öncelik ve kategori kurallarına göre yanıt ve çözüm sürelerinin tanımlanması.
* **İhlal ve Risk Takibi:** SLA süresi dolmak üzere olan talepler için erken uyarı (`SLAAtRisk`) ve süresi aşan talepler için ihlal (`SLABreach`) tespiti.
* **Otomatik Kontrol:** Zamanlanmış görevlerle çalışabilen `check_sla_breaches` yönetim komutu.

### 3. Kalite Yönetimi ve KPI (`quality`)
* **Düzeltici Faaliyetler (Corrective Actions):** Manuel veya SLA ihlalleri/düşük memnuniyet skorları sonrası otomatik tetiklenen düzeltici faaliyet süreçleri.
* **Standart Operasyon Prosedürleri (SOP):** Kurumsal prosedürlerin oluşturulması, versiyonlanması ve yayınlanması.
* **Memnuniyet Anketleri (Surveys):** Çözülen talepler sonrası kullanıcı geri bildirimlerinin toplanması ve memnuniyet sonuçlarının analizi.
* **KPI Raporlama:** Hedeflenen ve gerçekleşen performans göstergelerinin raporlanması.

### 4. Kullanıcı ve Yetki Yönetimi (`accounts`)
* Rol tabanlı erişim kontrolü (`decorators.py` ile özelleştirilmiş yetkilendirme).
* Kullanıcı listeleme, oluşturma ve profil yönetimi.

---

## 🛠️ Teknoloji Yığını

* **Backend:** Python, Django
* **Test & Kalite:** `pytest`, `pytest-django`, `flake8`
* **CI/CD:** GitHub Actions (`.github/workflows/ci.yml`)
* **Veritabanı:** SQLite (Geliştirme ortamı varsayılanı) / Django ORM uyumlu veritabanları

---

## 📁 Proje Mimarisi

```text
sds07-service-desk-main/
├── accounts/           # Kullanıcı kimlik doğrulama, rol ve yetki yönetimi
├── config/             # Ana Django proje ayarları (settings, urls, wsgi/asgi)
├── docs/               # Yazılım Tasarım Dokümanları (SDD), izlenebilirlik matrisi ve test raporları
│   ├── sdd/            # Mimari ve denetim kaydı dokümantasyonu
│   └── test/           # Test planı ve test sonuç raporları
├── quality/            # Kalite süreçleri, prosedürler, anketler, düzeltici faaliyetler ve KPI
├── sla/                # SLA kuralları, risk/ihlal takibi ve periyodik kontrol komutları
├── tickets/            # Destek talepleri, değişiklik yönetimi, yorumlar ve audit log
├── .github/workflows/  # Otomatik test ve CI iş akışları
├── manage.py           # Django yönetim betiği
├── pytest.ini          # Pytest yapılandırması
└── requirements.txt    # Proje bağımlılıkları
```

---

## ⚙️ Kurulum ve Çalıştırma

### 1. Depoyu Klonlayın
```bash
git clone <repo-url>
cd sds07-service-desk-main
```

### 2. Sanal Ortam (Virtual Environment) Oluşturun ve Aktifleştirin
```bash
python -m venv venv
# Windows için:
venv\Scripts\activate
# macOS / Linux için:
source venv/bin/activate
```

### 3. Bağımlılıkları Yükleyin
```bash
pip install -r requirements.txt
```

### 4. Veritabanı Migrasyonlarını Uygulayın
```bash
python manage.py migrate
```

### 5. Başlangıç ve Demo Verilerini Yükleyin (İsteğe Bağlı)
KPI hedeflerini ve örnek sistem verilerini yüklemek için özel yönetim komutlarını kullanabilirsiniz:
```bash
python manage.py load_kpi_targets
python manage.py seed_demo_data
```

### 6. Yönetici (Superuser) Hesabı Oluşturun
```bash
python manage.py createsuperuser
```

### 7. Geliştirme Sunucusunu Başlatın
```bash
python manage.py runserver
```
Uygulamaya tarayıcınız üzerinden `http://127.0.0.1:8000/` adresinden erişebilirsiniz.

---

## ⚡ Yönetim Komutları (Management Commands)

Sistem bakımını ve otomasyonunu sağlamak için aşağıdaki özel Django komutları mevcuttur:

| Komut | Açıklama |
| :--- | :--- |
| `python manage.py check_sla_breaches` | Açık talepleri tarayarak SLA riski taşıyan veya süresi dolmuş talepleri tespit eder. |
| `python manage.py load_kpi_targets` | Kalite modülü için varsayılan KPI hedeflerini veritabanına yükler. |
| `python manage.py seed_demo_data` | Test ve sunum amaçlı örnek kullanıcı, talep ve kalite verileri oluşturur. |

---

## 🧪 Testleri Çalıştırma

Projede birim ve entegrasyon testleri `pytest` kullanılarak yazılmıştır. Tüm test paketini çalıştırmak için:

```bash
pytest
```

Belirli bir modülün testlerini çalıştırmak için:

```bash
pytest tickets/
pytest sla/
pytest quality/
```

---

## 📚 Dokümantasyon

Projenin teknik tasarım detayları, gereksinim izlenebilirlik matrisi ve test süreçleri `docs/` dizini altında yer almaktadır:
* **Tasarım & Denetim:** `docs/sdd/4.3-audit-log.md`, `docs/sdd/traceability.md`
* **Test Süreçleri:** `docs/test/test-plan.md`, `docs/test/test-report.md`
````[cite: 1]
