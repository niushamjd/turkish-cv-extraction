"""Value pools for the rule-based profile generator.

Real school, city and company names are used so the surface text looks like real CVs;
the people are invented.
"""

FIRST_NAMES_F = ["Ayşe", "Fatma", "Zeynep", "Elif", "Merve", "Büşra", "Esra", "Özge", "Gizem", "Ece",
                 "Şeyma", "İrem", "Duygu", "Gül", "Selin", "Derya", "Cansu", "Tuğba", "Sıla", "Nazlı",
                 "Ebru", "Hülya", "Pınar", "Ilgın", "Çağla", "Defne", "Begüm", "Melis"]
FIRST_NAMES_M = ["Mehmet", "Mustafa", "Ahmet", "Ali", "Hüseyin", "Emre", "Burak", "Oğuz", "Can", "Kaan",
                 "Serkan", "Murat", "Okan", "Barış", "Yiğit", "Tolga", "Çağrı", "Şükrü", "Doğan", "İsmail",
                 "Ömer", "Onur", "Uğur", "Berk", "Eren", "Gökhan", "Halil", "Furkan"]
SECOND_NAMES = ["Nur", "Can", "Deniz", "Su", "Kemal", "Ali", "Naz", "Ece"]
SURNAMES = ["Yılmaz", "Kaya", "Demir", "Şahin", "Çelik", "Yıldız", "Yıldırım", "Öztürk", "Aydın", "Özdemir",
            "Arslan", "Doğan", "Kılıç", "Aslan", "Çetin", "Kara", "Koç", "Kurt", "Özkan", "Şimşek",
            "Polat", "Erdoğan", "Güneş", "Acar", "Aktaş", "Bulut", "Karaca", "Uçar", "Tekin", "Ünal",
            "Güler", "Işık", "Erkan", "Sarı", "Bozkurt", "Ateş", "Ekinci", "Çakır", "Gündoğdu", "Uzun"]

CITIES = ["İstanbul", "Ankara", "İzmir", "Bursa", "Antalya", "Kocaeli", "Eskişehir", "Konya", "Kayseri",
          "Gaziantep", "Adana", "Mersin", "Samsun", "Trabzon", "Denizli", "Sakarya", "Tekirdağ"]
# Big cities get picked more often.
CITY_WEIGHTS = [30, 18, 12, 6, 5, 5, 3, 3, 2, 2, 2, 2, 2, 2, 2, 2, 2]
DISTRICTS = {
    "İstanbul": ["Kadıköy", "Beşiktaş", "Ataşehir", "Üsküdar", "Şişli", "Bakırköy", "Maltepe", "Sarıyer"],
    "Ankara": ["Çankaya", "Yenimahalle", "Keçiören", "Etimesgut"],
    "İzmir": ["Karşıyaka", "Bornova", "Konak", "Buca"],
}

UNIVERSITIES = [
    ("Orta Doğu Teknik Üniversitesi", "Ankara"), ("İstanbul Teknik Üniversitesi", "İstanbul"),
    ("Boğaziçi Üniversitesi", "İstanbul"), ("Bilkent Üniversitesi", "Ankara"),
    ("Hacettepe Üniversitesi", "Ankara"), ("Ankara Üniversitesi", "Ankara"),
    ("İstanbul Üniversitesi", "İstanbul"), ("Yıldız Teknik Üniversitesi", "İstanbul"),
    ("Ege Üniversitesi", "İzmir"), ("Dokuz Eylül Üniversitesi", "İzmir"),
    ("Gazi Üniversitesi", "Ankara"), ("Marmara Üniversitesi", "İstanbul"),
    ("Koç Üniversitesi", "İstanbul"), ("Sabancı Üniversitesi", "İstanbul"),
    ("Anadolu Üniversitesi", "Eskişehir"), ("Eskişehir Osmangazi Üniversitesi", "Eskişehir"),
    ("Uludağ Üniversitesi", "Bursa"), ("Selçuk Üniversitesi", "Konya"),
    ("Erciyes Üniversitesi", "Kayseri"), ("Akdeniz Üniversitesi", "Antalya"),
    ("Karadeniz Teknik Üniversitesi", "Trabzon"), ("Çukurova Üniversitesi", "Adana"),
    ("Sakarya Üniversitesi", "Sakarya"), ("Kocaeli Üniversitesi", "Kocaeli"),
    ("Özyeğin Üniversitesi", "İstanbul"), ("TOBB Ekonomi ve Teknoloji Üniversitesi", "Ankara"),
    ("İzmir Yüksek Teknoloji Enstitüsü", "İzmir"), ("Pamukkale Üniversitesi", "Denizli"),
]
HIGH_SCHOOL_KINDS = ["Anadolu Lisesi", "Fen Lisesi", "Lisesi", "Anadolu Lisesi", "Koleji"]
VOCATIONAL_SCHOOLS = ["Meslek Yüksekokulu", "Teknik Bilimler Meslek Yüksekokulu"]

# Each field: majors (bachelor), master majors, positions by seniority, skills, companies,
# and description bullet templates ({tool} is filled from the field's skills).
FIELDS = {
    "software": {
        "headlines": ["Yazılım Mühendisi", "Backend Geliştirici", "Full Stack Geliştirici", "Mobil Uygulama Geliştirici"],
        "majors": ["Bilgisayar Mühendisliği", "Yazılım Mühendisliği", "Bilgisayar Bilimleri", "Elektrik-Elektronik Mühendisliği"],
        "masters": ["Bilgisayar Mühendisliği", "Yazılım Mühendisliği", "Bilişim Sistemleri"],
        "intern": ["Yazılım Stajyeri", "Stajyer Yazılım Geliştirici", "Stajyer"],
        "junior": ["Yazılım Geliştirici", "Jr. Yazılım Mühendisi", "Backend Developer", "Frontend Geliştirici"],
        "senior": ["Kıdemli Yazılım Mühendisi", "Senior Backend Developer", "Takım Lideri", "Yazılım Mimarı"],
        "skills": ["Python", "Java", "C#", ".NET Core", "JavaScript", "TypeScript", "React", "Node.js", "Spring Boot",
                   "SQL", "PostgreSQL", "MongoDB", "Docker", "Kubernetes", "Git", "REST API", "Microservices",
                   "Redis", "RabbitMQ", "Kafka", "AWS", "Linux", "Go", "Kotlin", "Swift", "Flutter", "CI/CD"],
        "companies": ["Trendyol", "Getir", "Hepsiburada", "Turkcell Teknoloji", "Aselsan", "Havelsan", "Logo Yazılım",
                      "Insider", "Peak Games", "Yemeksepeti", "Papara", "Param", "Obss", "Kafein Teknoloji",
                      "Turkish Technology", "Garanti BBVA Teknoloji", "Akbank Teknoloji", "Sahibinden.com", "Mobven"],
        "bullets": [
            "{tool} kullanarak mikroservis tabanlı sipariş yönetim sisteminin geliştirilmesi",
            "{tool} ile REST API'lerin tasarlanması ve geliştirilmesi",
            "Mevcut sistemlerin {tool} altyapısına taşınması ve performans iyileştirmeleri",
            "Birim ve entegrasyon testlerinin yazılması, kod kapsamının %80'in üzerine çıkarılması",
            "{tool} ile CI/CD süreçlerinin kurulması ve otomasyonu",
            "Kod inceleme (code review) süreçlerine katılım ve genç geliştiricilere mentorluk",
            "Ödeme sistemleri entegrasyonlarının geliştirilmesi ve bakımı",
            "{tool} tabanlı web arayüzlerinin geliştirilmesi",
            "Veritabanı sorgularının optimize edilerek yanıt sürelerinin %40 azaltılması",
            "Agile/Scrum metodolojisiyle iki haftalık sprintlerde çalışma",
            "Müşteri taleplerine yönelik yeni özelliklerin analiz edilip hayata geçirilmesi",
            "Canlı ortamda yaşanan hataların analizi ve giderilmesi",
        ],
    },
    "data": {
        "headlines": ["Veri Bilimci", "Veri Analisti", "Makine Öğrenmesi Mühendisi", "Veri Mühendisi"],
        "majors": ["İstatistik", "Matematik", "Endüstri Mühendisliği", "Bilgisayar Mühendisliği", "Ekonometri"],
        "masters": ["Veri Bilimi", "İstatistik", "Yapay Zeka", "Bilgisayar Mühendisliği"],
        "intern": ["Veri Bilimi Stajyeri", "Stajyer Veri Analisti", "Stajyer"],
        "junior": ["Veri Analisti", "Jr. Veri Bilimci", "İş Zekası Uzmanı", "Veri Mühendisi"],
        "senior": ["Kıdemli Veri Bilimci", "Makine Öğrenmesi Mühendisi", "Veri Bilimi Takım Lideri"],
        "skills": ["Python", "R", "SQL", "Pandas", "NumPy", "scikit-learn", "TensorFlow", "PyTorch", "Spark",
                   "Power BI", "Tableau", "Excel", "Airflow", "BigQuery", "Hadoop", "NLP", "Makine Öğrenmesi",
                   "İstatistiksel Modelleme", "A/B Testi", "Looker"],
        "companies": ["Turkcell", "Vodafone Türkiye", "Türk Telekom", "Garanti BBVA", "Yapı Kredi", "Akbank",
                      "İş Bankası", "Migros", "LC Waikiki", "Trendyol", "Getir", "Arçelik", "Koç Sistem",
                      "Turkish Airlines", "Pegasus Hava Yolları", "Hepsiburada"],
        "bullets": [
            "{tool} ile müşteri kaybı (churn) tahmin modelinin geliştirilmesi",
            "{tool} kullanılarak yönetime yönelik haftalık raporların ve dashboardların hazırlanması",
            "Kampanya etkinliğini ölçmek için A/B testlerinin tasarlanması ve analizi",
            "{tool} ile veri hatlarının (ETL) kurulması ve günlük çalışan işlerin bakımı",
            "Kredi skorlama modellerinin performansının izlenmesi ve yeniden eğitilmesi",
            "Müşteri segmentasyonu çalışmaları ile pazarlama ekibine içgörü sağlanması",
            "Talep tahmini modeliyle stok maliyetlerinin %15 azaltılmasına katkı",
            "Türkçe metinler için {tool} tabanlı duygu analizi modeli geliştirilmesi",
            "İş birimlerinden gelen ad-hoc veri taleplerinin karşılanması",
            "Veri kalitesi kontrollerinin otomatikleştirilmesi",
        ],
    },
    "marketing": {
        "headlines": ["Dijital Pazarlama Uzmanı", "Pazarlama Müdürü", "Marka Yöneticisi", "Sosyal Medya Uzmanı"],
        "majors": ["İşletme", "Halkla İlişkiler ve Tanıtım", "Reklamcılık", "İletişim", "Pazarlama"],
        "masters": ["Pazarlama", "İşletme (MBA)", "Kurumsal İletişim"],
        "intern": ["Pazarlama Stajyeri", "Stajyer"],
        "junior": ["Dijital Pazarlama Uzmanı", "Sosyal Medya Uzmanı", "Pazarlama Uzman Yardımcısı", "İçerik Editörü"],
        "senior": ["Pazarlama Müdürü", "Kıdemli Marka Yöneticisi", "Dijital Pazarlama Takım Lideri"],
        "skills": ["Google Ads", "Meta Ads", "SEO", "SEM", "Google Analytics", "Hootsuite", "Canva", "Adobe Photoshop",
                   "İçerik Pazarlaması", "E-posta Pazarlaması", "CRM", "HubSpot", "Marka Yönetimi", "Excel"],
        "companies": ["Unilever Türkiye", "Procter & Gamble", "Ülker", "Eti Gıda", "Coca-Cola İçecek", "Boyner",
                      "Koton", "DeFacto", "Mavi", "Turkcell", "Ogilvy İstanbul", "Medianova", "Hürriyet", "Sabancı Holding"],
        "bullets": [
            "{tool} kampanyalarının planlanması, yönetimi ve bütçe optimizasyonu",
            "Marka sosyal medya hesaplarının içerik takviminin hazırlanması",
            "{tool} ile web sitesi trafiğinin analiz edilip raporlanması",
            "Influencer iş birliklerinin yürütülmesi",
            "Yeni ürün lansmanı için 360 derece iletişim planının hazırlanması",
            "Organik trafiğin bir yılda %60 artırılması",
            "Ajanslarla koordinasyon ve kreatif brief hazırlanması",
            "Rakip analizi ve pazar araştırmalarının yürütülmesi",
            "E-posta bültenlerinin hazırlanması ve açılma oranlarının takibi",
        ],
    },
    "finance": {
        "headlines": ["Finansal Analist", "Muhasebe Uzmanı", "Mali Müşavir", "Denetçi"],
        "majors": ["İktisat", "İşletme", "Maliye", "Uluslararası Ticaret ve Finansman", "Bankacılık ve Finans"],
        "masters": ["Finans", "İşletme (MBA)", "Muhasebe ve Denetim"],
        "intern": ["Finans Stajyeri", "Denetim Stajyeri", "Stajyer"],
        "junior": ["Finansal Analist", "Muhasebe Uzmanı", "Denetçi Yardımcısı", "Müfettiş Yardımcısı"],
        "senior": ["Kıdemli Finansal Analist", "Finans Müdürü", "Kıdemli Denetçi", "Bütçe ve Raporlama Müdürü"],
        "skills": ["Excel", "SAP FI", "Logo Tiger", "Netsis", "Finansal Modelleme", "Bütçeleme", "UFRS", "VUK",
                   "Power BI", "Bloomberg", "Maliyet Muhasebesi", "Nakit Akış Yönetimi", "SQL"],
        "companies": ["PwC Türkiye", "Deloitte Türkiye", "KPMG Türkiye", "EY Türkiye", "Garanti BBVA", "İş Bankası",
                      "Ziraat Bankası", "Halkbank", "Vakıfbank", "Koç Holding", "Sabancı Holding", "Anadolu Efes",
                      "Tüpraş", "Ford Otosan", "Borusan Holding"],
        "bullets": [
            "Aylık ve yıllık bütçe hazırlık süreçlerinin yürütülmesi",
            "{tool} ile finansal raporların hazırlanması ve yönetime sunulması",
            "UFRS'ye uygun konsolide finansal tabloların hazırlanması",
            "Bağımsız denetim projelerinde saha çalışmalarının yürütülmesi",
            "Nakit akış tahminlerinin hazırlanması ve takibi",
            "Yatırım projeleri için fizibilite ve finansal modelleme çalışmaları",
            "Vergi beyannamelerinin hazırlanması ve mevzuat takibi",
            "{tool} sistemine geçiş projesinde kilit kullanıcı olarak görev alma",
            "Maliyet analizleri ile operasyonel giderlerin %10 azaltılması",
        ],
    },
    "mechanical": {
        "headlines": ["Makine Mühendisi", "Üretim Mühendisi", "Proje Mühendisi", "Kalite Mühendisi"],
        "majors": ["Makine Mühendisliği", "Endüstri Mühendisliği", "Mekatronik Mühendisliği", "Otomotiv Mühendisliği"],
        "masters": ["Makine Mühendisliği", "Endüstri Mühendisliği", "Mekatronik"],
        "intern": ["Üretim Stajyeri", "Stajyer Mühendis", "Stajyer"],
        "junior": ["Makine Mühendisi", "Üretim Mühendisi", "Kalite Mühendisi", "Ar-Ge Mühendisi", "Proses Mühendisi"],
        "senior": ["Kıdemli Proje Mühendisi", "Üretim Müdürü", "Ar-Ge Takım Lideri", "Fabrika Müdürü"],
        "skills": ["AutoCAD", "SolidWorks", "CATIA", "ANSYS", "MATLAB", "Lean Manufacturing", "Six Sigma", "FMEA",
                   "ISO 9001", "SAP PP", "PLC", "Kaizen", "5S", "GD&T", "Minitab"],
        "companies": ["Ford Otosan", "Tofaş", "Arçelik", "Vestel", "Bosch Türkiye", "Aselsan", "Roketsan",
                      "TUSAŞ", "Baykar", "Otokar", "Karsan", "BSH Türkiye", "Beko", "Kordsa", "Şişecam"],
        "bullets": [
            "{tool} ile yeni ürün parçalarının tasarımı ve teknik resimlerinin hazırlanması",
            "Üretim hattında {tool} çalışmalarıyla verimliliğin %12 artırılması",
            "Tedarikçi kalite denetimlerinin yapılması",
            "{tool} kullanılarak yapısal analizlerin gerçekleştirilmesi",
            "Kalite problemlerinin kök neden analizi (8D) ile çözülmesi",
            "Yeni üretim hattı kurulum projesinin yürütülmesi",
            "Bakım planlarının hazırlanması ve arıza sürelerinin azaltılması",
            "Prototip üretimi ve test süreçlerinin koordinasyonu",
            "İş sağlığı ve güvenliği kurallarına uygun çalışma ortamının sağlanması",
        ],
    },
    "hr": {
        "headlines": ["İnsan Kaynakları Uzmanı", "İşe Alım Uzmanı", "İK İş Ortağı"],
        "majors": ["Çalışma Ekonomisi ve Endüstri İlişkileri", "Psikoloji", "İşletme", "Kamu Yönetimi", "Sosyoloji"],
        "masters": ["İnsan Kaynakları Yönetimi", "Örgütsel Psikoloji", "İşletme (MBA)"],
        "intern": ["İnsan Kaynakları Stajyeri", "Stajyer"],
        "junior": ["İnsan Kaynakları Uzmanı", "İşe Alım Uzmanı", "Bordro Uzmanı", "İK Uzman Yardımcısı"],
        "senior": ["İnsan Kaynakları Müdürü", "Kıdemli İK İş Ortağı", "Yetenek Kazanımı Takım Lideri"],
        "skills": ["İşe Alım", "Mülakat Teknikleri", "Bordro", "SAP HR", "Workday", "LinkedIn Recruiter",
                   "Performans Yönetimi", "Eğitim ve Gelişim", "İş Hukuku", "Excel", "Yetkinlik Bazlı Mülakat"],
        "companies": ["Kariyer.net", "Adecco Türkiye", "Randstad", "Koç Holding", "Sabancı Holding", "Turkcell",
                      "Migros", "BİM", "Şok Marketler", "Türk Hava Yolları", "Enerjisa", "Doğuş Grubu"],
        "bullets": [
            "Teknik ve teknik olmayan pozisyonlar için uçtan uca işe alım süreçlerinin yönetimi",
            "{tool} kullanılarak aday havuzunun oluşturulması",
            "Yıllık performans değerlendirme sürecinin koordinasyonu",
            "Oryantasyon programlarının planlanması ve yürütülmesi",
            "Aylık bordro süreçlerinin hatasız tamamlanması",
            "Çalışan bağlılığı anketinin yürütülmesi ve aksiyon planlarının hazırlanması",
            "Üniversite kariyer fuarlarında şirketin temsil edilmesi",
            "Eğitim ihtiyaç analizi ve yıllık eğitim planının hazırlanması",
        ],
    },
}
FIELD_WEIGHTS = {"software": 30, "data": 15, "marketing": 12, "finance": 15, "mechanical": 15, "hr": 8}

LANGUAGES = ["İngilizce", "Almanca", "Fransızca", "İspanyolca", "Rusça", "Arapça", "İtalyanca", "Japonca"]
LANGUAGE_WEIGHTS = [60, 15, 8, 6, 4, 3, 2, 2]
# Each CV uses one level style; the label keeps the level exactly as printed.
LEVEL_STYLES = [
    ["Başlangıç", "Orta", "İyi", "İleri", "Çok İyi"],
    ["A1", "A2", "B1", "B2", "C1", "C2"],
    ["Temel", "Orta", "İleri"],
    ["Okuma: İyi, Yazma: Orta, Konuşma: Orta", "Okuma: İleri, Yazma: İleri, Konuşma: İyi"],
    ["Beginner", "Intermediate", "Upper-Intermediate", "Advanced", "Fluent"],
]

SUMMARIES = [
    "{years} yıllık deneyime sahip, {field_word} alanında çalışan, takım çalışmasına yatkın ve sürekli öğrenmeye açık bir profesyonelim.",
    "{field_word} alanında {years} yıldır çalışıyorum. Problem çözme, analitik düşünme ve iletişim becerilerim güçlüdür.",
    "Sonuç odaklı, sorumluluk sahibi ve yeni teknolojilere meraklıyım. {field_word} alanında kariyerimi ilerletmek istiyorum.",
    "{field_word} alanında edindiğim tecrübeyi dinamik ve yenilikçi bir ekipte değerlendirmeyi hedefliyorum.",
]
FIELD_WORDS = {"software": "yazılım geliştirme", "data": "veri bilimi ve analitik", "marketing": "dijital pazarlama",
               "finance": "finans ve muhasebe", "mechanical": "üretim ve mühendislik", "hr": "insan kaynakları"}

CERTIFICATES = {
    "software": ["AWS Certified Developer – Associate", "Oracle Certified Professional, Java SE", "Certified Kubernetes Application Developer"],
    "data": ["Google Data Analytics Sertifikası", "TensorFlow Developer Certificate", "Microsoft Certified: Power BI Data Analyst"],
    "marketing": ["Google Ads Sertifikası", "HubSpot Inbound Marketing", "Meta Certified Digital Marketing Associate"],
    "finance": ["SMMM Ruhsatı", "SPK Düzey 3 Lisansı", "CFA Level I"],
    "mechanical": ["Six Sigma Green Belt", "İSG C Sınıfı Sertifikası", "PMP"],
    "hr": ["SHRM-CP", "İnsan Kaynakları Yönetimi Sertifika Programı", "Koçluk Sertifikası (ICF)"],
}
HOBBIES = ["Fotoğrafçılık", "Satranç", "Koşu", "Kitap okumak", "Seyahat", "Yüzme", "Gitar", "Doğa yürüyüşü", "Basketbol", "Yoga"]
