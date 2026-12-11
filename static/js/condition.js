(async function () {
  const { apiGet, escapeHtml, urgencyBadgeHtml, iconHtml, refreshIcons } = window.KindredAPI;

  // Tambahkan URL gambar (misal Unsplash / Wikimedia) per ID kondisi di sini.
  // Jika kondisi tidak ada di daftar ini, area gambar otomatis tersembunyi.
  const CONDITION_IMAGES = {
    // 1. Ciri Fisik / Anatomis (Wikimedia Commons & CDC)
    Clubfoot: {
      url: "https://upload.wikimedia.org/wikipedia/commons/8/82/Pied_bot%2C_varus_%C3%A9quin_%28bilateral%29.jpg",
      caption: "Contoh ciri fisik kaki pengkor (CTEV): telapak kaki melengkung ke dalam dan ke bawah sejak lahir.",
    },
    CleftLipPalate: {
      url: "https://upload.wikimedia.org/wikipedia/commons/3/32/Unilateral_and_Bilateral_Cleft_Lip_and_Palate.png",
      caption: "Ilustrasi celah pada bibir atas dan langit-langit mulut (satu sisi maupun dua sisi).",
    },
    Scoliosis: {
      url: "https://upload.wikimedia.org/wikipedia/commons/a/a7/Blausen_0785_Scoliosis_01.png",
      caption: "Ilustrasi kelengkungan tulang belakang menyamping (skoliosis) dibandingkan tulang belakang normal.",
    },
    Achondroplasia: {
      url: "https://upload.wikimedia.org/wikipedia/commons/a/aa/Achondroplasia_2.jpg",
      caption: "Contoh perawakan tubuh pendek tidak proporsional (lengan dan tungkai lebih pendek) pada akondroplasia.",
    },
    LimbDifference: {
      url: "https://www.armdynamics.com/hs-fs/hubfs/Amputation-2.jpg?width=1200&height=800&name=Amputation-2.jpg",
      caption: "Alat bantu lengan prostetik untuk mendukung kemandirian aktivitas anak dengan perbedaan anggota gerak.",
    },
    SpinaBifida: {
      url: "https://upload.wikimedia.org/wikipedia/commons/5/5a/3D_Medical_Animation_Spina_Bifida.jpg",
      caption: "Ilustrasi medis celah pada tulang belakang (spina bifida) yang memengaruhi saraf tubuh bagian bawah.",
    },
    Microcephaly: {
      url: "https://archive.cdc.gov/www_cdc_gov/ncbddd/birthdefects/surveillancemanual/quick-reference-handbook/microcephaly_html_files/Fig.-12.-Measurement-of-head-size.jpg",
      caption: "Ilustrasi pemeriksaan lingkar kepala bayi untuk mendeteksi ukuran kepala yang lebih kecil dari standar usia.",
    },
    Macrocephaly: {
      url: "https://cetromedical.se/wp-content/uploads/2025/08/Bebis-huvudmatband.jpg",
      caption: "Pengukuran lingkar kepala rutin pada bayi untuk memantau pertumbuhan kepala.",
    },
    Hydrocephalus: {
      url: "https://upload.wikimedia.org/wikipedia/commons/a/a8/Hydrocephalus_Shunt_Adult.png",
      caption: "Ilustrasi selang VP shunt untuk mengalirkan kelebihan cairan otak pada kondisi hidrosefalus.",
    },
    DownSyndrome: {
      url: "https://upload.wikimedia.org/wikipedia/commons/0/03/Boy_with_Down_Syndrome.JPG",
      caption: "Anak dengan Sindrom Down yang tampak ceria; stimulasi dini dan dukungan keluarga sangat membantu perkembangannya.",
    },

    // 2. Alat Bantu & Sensori
    HearingLoss: {
      url: "https://images.squarespace-cdn.com/content/v1/63cfd8ca14f6e861bd2a47bc/513df17e-34f9-470c-8d2d-3a7d024ac4ab/childrens-hearing-aids-newbury-thatcham.jpg",
      caption: "Alat bantu dengar (ABD) khusus anak untuk membantu menangkap suara percakapan sejak dini.",
    },
    ConductiveHL: {
      url: "https://images.squarespace-cdn.com/content/v1/63cfd8ca14f6e861bd2a47bc/513df17e-34f9-470c-8d2d-3a7d024ac4ab/childrens-hearing-aids-newbury-thatcham.jpg",
      caption: "Alat bantu dengar yang dapat membantu bila hambatan suara masih menetap setelah penanganan THT.",
    },
    SensorineuralHL: {
      url: "https://images.squarespace-cdn.com/content/v1/63cfd8ca14f6e861bd2a47bc/513df17e-34f9-470c-8d2d-3a7d024ac4ab/childrens-hearing-aids-newbury-thatcham.jpg",
      caption: "Penggunaan alat bantu dengar (ABD) atau implan koklea sejak dini membantu perkembangan bicara anak.",
    },
    MixedHL: {
      url: "https://images.squarespace-cdn.com/content/v1/63cfd8ca14f6e861bd2a47bc/513df17e-34f9-470c-8d2d-3a7d024ac4ab/childrens-hearing-aids-newbury-thatcham.jpg",
      caption: "Alat bantu dengar anak yang dipadukan dengan perawatan medis telinga tengah.",
    },
    UnilateralDeafness: {
      url: "https://images.squarespace-cdn.com/content/v1/63cfd8ca14f6e861bd2a47bc/513df17e-34f9-470c-8d2d-3a7d024ac4ab/childrens-hearing-aids-newbury-thatcham.jpg",
      caption: "Alat bantu dengar untuk membantu anak menangkap arah suara meski gangguan hanya di satu telinga.",
    },

    Deafness: {
      url: "https://www.aussiedeafkids.org.au/wp-content/uploads/2025/06/how-audiologists-test-hearing.jpg",
      caption: "Komunikasi menggunakan bahasa isyarat membantu anak tunarungu mengekspresikan diri dan belajar optimal.",
    },
    BilateralDeafness: {
      url: "https://www.aussiedeafkids.org.au/wp-content/uploads/2025/06/how-audiologists-test-hearing.jpg",
      caption: "Bahasa isyarat serta alat bantu dengar atau implan koklea mendukung perkembangan bahasa anak.",
    },

    VisualImpairment: {
      url: "https://creativeworldschool.com/wp-content/uploads/2020/07/boy-magnifying-glass-1-scaled-1.jpg",
      caption: "Penggunaan alat bantu optik seperti kaca pembesar membantu anak memaksimalkan sisa penglihatannya.",
    },
    LowVision: {
      url: "https://creativeworldschool.com/wp-content/uploads/2020/07/boy-magnifying-glass-1-scaled-1.jpg",
      caption: "Kaca pembesar dan huruf cetak besar membantu anak dengan low vision membaca lebih nyaman.",
    },

    Blindness: {
      url: "https://www.pathstoliteracy.org/wp-content/uploads/2022/04/tactile_books.jpeg",
      caption: "Buku taktil (raba) dan huruf Braille melatih indra perabaan anak tunanetra dalam belajar.",
    },
    DeafBlindness: {
      url: "https://www.perkins.org/wp-content/uploads/2018/10/ptasl4.jpg",
      caption: "Komunikasi isyarat raba (tactile sign language) sebagai jembatan komunikasi utama anak tunanetra-tuli.",
    },

    MobilityImpairment: {
      url: "https://kidscarehomehealth.com/wp-content/uploads/2024/03/KCHH-Physical-Therapy-2.jpg",
      caption: "Sesi fisioterapi dan alat bantu jalan membantu melatih kekuatan otot serta keseimbangan anak.",
    },
    CerebralPalsy: {
      url: "https://kidscarehomehealth.com/wp-content/uploads/2024/03/KCHH-Physical-Therapy-2.jpg",
      caption: "Latihan fisioterapi dini bersama terapis untuk meningkatkan kontrol postur dan gerak anak Cerebral Palsy.",
    },
    SpasticCP: {
      url: "https://kidscarehomehealth.com/wp-content/uploads/2024/03/KCHH-Physical-Therapy-2.jpg",
      caption: "Fisioterapi dan latihan gerak terarah membantu mengurangi kekakuan otot pada tipe spastik.",
    },
    SpinalMuscularAtrophy: {
      url: "https://kidscarehomehealth.com/wp-content/uploads/2024/03/KCHH-Physical-Therapy-2.jpg",
      caption: "Pendampingan fisioterapi dan alat bantu mobilitas mendukung aktivitas harian anak dengan kelemahan otot.",
    },
    MuscularDystrophy: {
      url: "https://kidscarehomehealth.com/wp-content/uploads/2024/03/KCHH-Physical-Therapy-2.jpg",
      caption: "Rehabilitasi fisik teratur membantu mempertahankan kekuatan otot dan mobilitas anak lebih lama.",
    },

    // 3. Sesi Terapi & Dukungan Belajar
    AutismSpectrumDisorder: {
      url: "https://www.chatterboxpeds.com/wp-content/uploads/2024/05/IMG_0101.jpg",
      caption: "Sesi terapi bermain dan okupasi untuk melatih interaksi sosial, komunikasi, dan regulasi sensori anak.",
    },

    LanguageDisorder: {
      url: "https://cstacademy.com/wp-content/uploads/2024/04/How-Speech-Therapy-is-Used-in-a-Therapeutic-Preschool-Program.jpg",
      caption: "Sesi terapi wicara interaktif untuk membantu anak memahami dan menyusun kalimat sehari-hari.",
    },
    SpeechSoundDisorder: {
      url: "https://cstacademy.com/wp-content/uploads/2024/04/How-Speech-Therapy-is-Used-in-a-Therapeutic-Preschool-Program.jpg",
      caption: "Latihan artikulasi bersama terapis wicara agar pelafalan kata anak semakin jelas.",
    },
    Stuttering: {
      url: "https://cstacademy.com/wp-content/uploads/2024/04/How-Speech-Therapy-is-Used-in-a-Therapeutic-Preschool-Program.jpg",
      caption: "Pendampingan terapi wicara membantu anak berbicara lebih tenang dan lancar tanpa rasa cemas.",
    },

    ADHD: {
      url: "https://magnoliabehaviortherapy.com/wp-content/uploads/2025/04/little-boy-learns-words-from-cards-under-the-aba-t-2024-09-25-05-44-57-utc-copy.jpg",
      caption: "Meja belajar yang rapi dan minim gangguan visual membantu anak ADHD lebih mudah fokus.",
    },
    Dyslexia: {
      url: "https://i0.wp.com/blog.lovevery.com/wp-content/uploads/2024/12/EP93_C.png?fit=2560%2C1518&ssl=1",
      caption: "Media belajar huruf multisensori (dilihat, dipegang, dan diucapkan) sangat efektif untuk anak disleksia.",
    },
    Dyscalculia: {
      url: "https://framerusercontent.com/images/H9MlHK64mtIp7Sv6XYGCknPEEls.jpg?width=1536&height=1024",
      caption: "Alat peraga balok hitung konkret membantu anak memahami konsep angka dan jumlah secara visual.",
    },
    Dysgraphia: {
      url: "https://occupationaltherapy.com.au/wp-content/uploads/2018/06/Improving-Childs-Pencil-Grip-2.jpg",
      caption: "Latihan memegang pensil dan motorik halus dalam terapi okupasi membantu kenyamanan menulis anak.",
    },
    DevelopmentalCoordinationDisorder: {
      url: "https://pedsteam.com/wp-content/uploads/2025/03/IMG_7007-scaled.jpg",
      caption: "Latihan keseimbangan dan koordinasi gerak terstruktur membantu anak lebih percaya diri beraktivitas.",
    },

    // Lanjutan 2. Alat Bantu & Sensori (sambungan setelah CerebralPalsy)
    SpasticCP: {
      url: "https://kidscarehomehealth.com/wp-content/uploads/2024/03/KCHH-Physical-Therapy-2.jpg",
      caption: "Latihan peregangan dan fisioterapi rutin membantu mengurangi kekakuan otot pada Cerebral Palsy spastik.",
    },
    SpinalMuscularAtrophy: {
      url: "https://kidscarehomehealth.com/wp-content/uploads/2024/03/KCHH-Physical-Therapy-2.jpg",
      caption: "Dukungan alat bantu mobilitas dan terapi fisik menjaga kenyamanan postur serta kemandirian anak.",
    },
    MuscularDystrophy: {
      url: "https://kidscarehomehealth.com/wp-content/uploads/2024/03/KCHH-Physical-Therapy-2.jpg",
      caption: "Fisioterapi terarah dan alat bantu gerak membantu mempertahankan fungsi otot anak distrofi otot.",
    },

    // 3. Sesi Terapi & Dukungan Belajar
    AutismSpectrumDisorder: {
      url: "https://www.chatterboxpeds.com/wp-content/uploads/2024/05/IMG_0101.jpg",
      caption: "Terapi okupasi dan bermain sensori membantu anak autisme melatih regulasi diri serta interaksi sosial.",
    },

    LanguageDisorder: {
      url: "https://cstacademy.com/wp-content/uploads/2024/04/How-Speech-Therapy-is-Used-in-a-Therapeutic-Preschool-Program.jpg",
      caption: "Sesi terapi wicara membantu memperkaya kosakata dan pemahaman kalimat anak secara bertahap.",
    },
    SpeechSoundDisorder: {
      url: "https://cstacademy.com/wp-content/uploads/2024/04/How-Speech-Therapy-is-Used-in-a-Therapeutic-Preschool-Program.jpg",
      caption: "Latihan artikulasi bersama terapis wicara membantu anak mengucapkan bunyi huruf dan kata lebih jelas.",
    },
    Stuttering: {
      url: "https://cstacademy.com/wp-content/uploads/2024/04/How-Speech-Therapy-is-Used-in-a-Therapeutic-Preschool-Program.jpg",
      caption: "Pendampingan terapi wicara yang suportif melatih kelancaran berbicara dan rasa percaya diri anak.",
    },

    ADHD: {
      url: "https://magnoliabehaviortherapy.com/wp-content/uploads/2025/04/little-boy-learns-words-from-cards-under-the-aba-t-2024-09-25-05-44-57-utc-copy.jpg",
      caption: "Meja belajar rapi dan minim distraksi membantu anak dengan ADHD mempertahankan fokus saat belajar.",
    },
    Dyslexia: {
      url: "https://i0.wp.com/blog.lovevery.com/wp-content/uploads/2024/12/EP93_C.png?fit=2560%2C1518&ssl=1",
      caption: "Media huruf taktil dan metode belajar multisensori memudahkan anak disleksia mengenali bunyi kata.",
    },
    Dyscalculia: {
      url: "https://framerusercontent.com/images/H9MlHK64mtIp7Sv6XYGCknPEEls.jpg?width=1536&height=1024",
      caption: "Alat peraga konkret seperti balok hitung membantu anak diskalkulia memahami konsep angka secara visual.",
    },
    Dysgraphia: {
      url: "https://occupationaltherapy.com.au/wp-content/uploads/2018/06/Improving-Childs-Pencil-Grip-2.jpg",
      caption: "Latihan motorik halus dan koreksi cara memegang pensil membantu kenyamanan menulis anak disgrafia.",
    },
    DevelopmentalCoordinationDisorder: {
      url: "https://pedsteam.com/wp-content/uploads/2025/03/IMG_7007-scaled.jpg",
      caption: "Permainan keseimbangan dalam terapi okupasi melatih koordinasi gerak tubuh dan kelincahan anak.",
    },

    // 4. Fisioterapi & Rehabilitasi Motorik Lanjutan
    Amputation: {
      url: "https://www.protechortho.com/wp-content/uploads/2026/11/PTO-2-article-2.png",
      caption: "Latihan mobilitas dengan prostesis membantu anak beraktivitas dan bermain dengan percaya diri.",
    },
    SpinalCordInjury: {
      url: "https://kidscarehomehealth.com/wp-content/uploads/2024/03/KCHH-Physical-Therapy-2.jpg",
      caption: "Rehabilitasi fisik terpadu membantu mengoptimalkan kekuatan tubuh dan kemandirian mobilitas anak.",
    },
    AtaxicCP: {
      url: "https://www.tipofthetonguerehab.com/wp-content/uploads/2025/02/How-Physical-Therapy-Improves-Childrens-Balance-1.png",
      caption: "Latihan keseimbangan dan koordinasi membantu menstabilkan langkah anak pada Cerebral Palsy ataksik.",
    },
    DyskineticCP: {
      url: "https://www.tipofthetonguerehab.com/wp-content/uploads/2025/02/How-Physical-Therapy-Improves-Childrens-Balance-1.png",
      caption: "Terapi fisik membantu anak mengendalikan gerakan tidak disadari serta menjaga kenyamanan posisi tubuh.",
    },
    MixedCP: {
      url: "https://www.tipofthetonguerehab.com/wp-content/uploads/2025/02/How-Physical-Therapy-Improves-Childrens-Balance-1.png",
      caption: "Program fisioterapi individual menyesuaikan kombinasi latihan kelenturan dan keseimbangan anak.",
    },
    TraumaticBrainInjury: {
      url: "https://vosct.com/wp-content/uploads/2024/07/children-exercising-with-balancing-discs-and-resis-2023-11-27-05-06-24-utc.jpeg",
      caption: "Rehabilitasi motorik dan kognitif bertahap mendukung pemulihan fungsi gerak serta fokus anak.",
    },
    DevelopmentalDelay: {
      url: "https://vosct.com/wp-content/uploads/2024/07/children-exercising-with-balancing-discs-and-resis-2023-11-27-05-06-24-utc.jpeg",
      caption: "Stimulasi gerak aktif melalui permainan terarah membantu mengejar tahapan tumbuh kembang anak.",
    },

    // 5. Terapi Wicara, Sensori, & Edukasi Khusus Lanjutan
    AutismLevel1: {
      url: "https://magnoliabehaviortherapy.com/wp-content/uploads/2025/04/little-boy-learns-words-from-cards-under-the-aba-t-2024-09-25-05-44-57-utc-copy.jpg",
      caption: "Dukungan visual dan latihan komunikasi sosial membantu kemandirian anak pada spektrum autisme level 1.",
    },
    AutismLevel2: {
      url: "https://magnoliabehaviortherapy.com/wp-content/uploads/2025/04/little-boy-learns-words-from-cards-under-the-aba-t-2024-09-25-05-44-57-utc-copy.jpg",
      caption: "Pendampingan terstruktur dengan kartu visual membantu anak memahami rutinitas dan mengekspresikan kebutuhan.",
    },
    AutismLevel3: {
      url: "https://magnoliabehaviortherapy.com/wp-content/uploads/2025/04/little-boy-learns-words-from-cards-under-the-aba-t-2024-09-25-05-44-57-utc-copy.jpg",
      caption: "Media komunikasi augmentatif (AAC) dan terapi intensif mendukung komunikasi dasar serta kenyamanan anak.",
    },

    CentralHL: {
      url: "https://www.aussiedeafkids.org.au/wp-content/uploads/2025/06/how-audiologists-test-hearing.jpg",
      caption: "Evaluasi audiologi dan pengaturan lingkungan belajar tenang membantu anak memproses informasi suara.",
    },
    FunctionalHL: {
      url: "https://www.aussiedeafkids.org.au/wp-content/uploads/2025/06/how-audiologists-test-hearing.jpg",
      caption: "Pemeriksaan pendengaran menyeluruh memastikan penanganan yang tepat serta dukungan psikologis bagi anak.",
    },

    CerebralVisualImpairment: {
      url: "https://beanandsprouts.com.au/cdn/shop/files/free-high-contrast-visual-stimulus-cards-for-babies-digital-printablebean-and-sprouts-toys-461192.jpg?v=1723879323&width=1946",
      caption: "Kartu stimulasi kontras tinggi membantu otak anak mengenali bentuk dan melatih fokus penglihatan.",
    },
    Dysphonia: {
      url: "https://www.agrowingunderstanding.com.au/wp-content/uploads/2021/09/AGU-Voice-Disorders.jpg",
      caption: "Terapi suara melatih teknik pernapasan dan penggunaan pita suara yang sehat agar suara anak tidak serak.",
    },

    GlobalDevelopmentalDelay: {
      url: "https://prospectkidsei.com/blog/wp-content/uploads/2024/03/What-is-Play-Therapy-And-How-Does-it-Work-1024x683.jpg",
      caption: "Intervensi dini melalui terapi bermain menstimulasi kemampuan motorik, bahasa, dan kognitif secara menyeluruh.",
    },
    IntellectualDisability: {
      url: "https://prospectkidsei.com/blog/wp-content/uploads/2024/03/What-is-Play-Therapy-And-How-Does-it-Work-1024x683.jpg",
      caption: "Pendampingan belajar individual membantu anak menguasai keterampilan hidup sehari-hari sesuai ritmenya.",
    },
    MildID: {
      url: "https://prospectkidsei.com/blog/wp-content/uploads/2024/03/What-is-Play-Therapy-And-How-Does-it-Work-1024x683.jpg",
      caption: "Bimbingan belajar konkret dan latihan kemandirian membantu anak berkembang optimal di sekolah dan rumah.",
    },
    ModerateID: {
      url: "https://prospectkidsei.com/blog/wp-content/uploads/2024/03/What-is-Play-Therapy-And-How-Does-it-Work-1024x683.jpg",
      caption: "Latihan rutin keterampilan fungsional dan komunikasi sederhana mendukung kemandirian aktivitas harian anak.",
    },
    SevereID: {
      url: "https://prospectkidsei.com/blog/wp-content/uploads/2024/03/What-is-Play-Therapy-And-How-Does-it-Work-1024x683.jpg",
      caption: "Pendampingan terpadu oleh keluarga dan terapis membantu anak membangun komunikasi dan rutinitas harian.",
    },
    ProfoundID: {
      url: "https://prospectkidsei.com/blog/wp-content/uploads/2024/03/What-is-Play-Therapy-And-How-Does-it-Work-1024x683.jpg",
      caption: "Stimulasi sensori dan perawatan penuh kasih sayang mendukung kenyamanan serta kualitas hidup anak.",
    },

    // 6. Pendampingan Belajar & Fokus ADHD
    InattentivePresentation: {
      url: "https://yourkidstable.com/wp-content/uploads/2024/03/visual-schedules-inside-pic-4-1.jpg",
      caption: "Jadwal visual langkah demi langkah membantu anak tetap terarah dan tidak mudah teralihkan saat bertugas.",
    },
    HyperactiveImpulsivePresentation: {
      url: "https://yourkidstable.com/wp-content/uploads/2024/03/visual-schedules-inside-pic-4-1.jpg",
      caption: "Rutinitas terstruktur dengan jeda aktivitas terarah membantu menyalurkan energi anak secara positif.",
    },
    CombinedPresentation: {
      url: "https://yourkidstable.com/wp-content/uploads/2024/03/visual-schedules-inside-pic-4-1.jpg",
      caption: "Kombinasi jadwal visual dan pendampingan konsisten membantu anak mengelola fokus sekaligus impulsivitas.",
    },

    // 7. Pemeriksaan Medis, EEG, & Skrining Bayi
    Epilepsy: {
      url: "https://www.hshs.org/HSHS/media/St-Johns/Services/Services-EEG-pediatric.jpg",
      caption: "Pemeriksaan rekam otak (EEG) aman dan tidak menyakitkan untuk memantau aktivitas listrik otak anak.",
    },
    CongenitalHypothyroidism: {
      url: "https://upload.wikimedia.org/wikipedia/commons/1/16/Phenylketonuria_testing.jpg",
      caption: "Skrining darah tumit bayi baru lahir (SHK) mendeteksi dini kekurangan hormon tiroid agar tumbuh kembang optimal.",
    },
    Phenylketonuria: {
      url: "https://upload.wikimedia.org/wikipedia/commons/1/16/Phenylketonuria_testing.jpg",
      caption: "Tes skrining metabolik bayi baru lahir memungkinkan pengaturan pola makan khusus sejak dini.",
    },

    TouretteSyndrome: {
      url: "https://unihealthsouthwoodshospital.com/wp-content/uploads/2026/02/Pedia-Checkup.jpeg",
      caption: "Konsultasi dokter anak dan terapi perilaku (CBIT) membantu anak mengelola tic dengan nyaman.",
    },
    AngelmanSyndrome: {
      url: "https://unihealthsouthwoodshospital.com/wp-content/uploads/2026/02/Pedia-Checkup.jpeg",
      caption: "Pemantauan tumbuh kembang terpadu bersama dokter dan terapis mendukung komunikasi serta motorik anak.",
    },
    FragileXSyndrome: {
      url: "https://unihealthsouthwoodshospital.com/wp-content/uploads/2026/02/Pedia-Checkup.jpeg",
      caption: "Evaluasi medis dan stimulasi wicara-okupasi sejak dini mengoptimalkan potensi belajar anak.",
    },
    KlinefelterSyndrome: {
      url: "https://unihealthsouthwoodshospital.com/wp-content/uploads/2026/02/Pedia-Checkup.jpeg",
      caption: "Pemantauan pertumbuhan berkala dan dukungan belajar membantu anak berkembang percaya diri.",
    },
    PraderWilliSyndrome: {
      url: "https://unihealthsouthwoodshospital.com/wp-content/uploads/2026/02/Pedia-Checkup.jpeg",
      caption: "Pendampingan dokter spesialis, pengaturan gizi, dan fisioterapi menjaga kesehatan serta kekuatan otot anak.",
    },
    RettSyndrome: {
      url: "https://unihealthsouthwoodshospital.com/wp-content/uploads/2026/02/Pedia-Checkup.jpeg",
      caption: "Perawatan multidisiplin dan terapi fisik membantu menjaga kelenturan gerak serta komunikasi anak.",
    },
    TurnerSyndrome: {
      url: "https://unihealthsouthwoodshospital.com/wp-content/uploads/2026/02/Pedia-Checkup.jpeg",
      caption: "Kontrol kesehatan dan pemantauan pertumbuhan rutin mendukung tumbuh kembang optimal sejak masa anak.",
    },
    WilliamsSyndrome: {
      url: "https://unihealthsouthwoodshospital.com/wp-content/uploads/2026/02/Pedia-Checkup.jpeg",
      caption: "Pemeriksaan kesehatan berkala dan terapi pendukung membantu mengasah kekuatan sosial serta motorik anak.",
    },
    FASD: {
      url: "https://unihealthsouthwoodshospital.com/wp-content/uploads/2026/02/Pedia-Checkup.jpeg",
      caption: "Deteksi dini dan pendampingan tumbuh kembang terstruktur membantu anak beradaptasi di rumah dan sekolah.",
    },

    // 8. Konseling Psikolog Anak, CBT, & Dukungan Gizi
    AnxietyDisorder: {
      url: "https://sunstonecounselors.com/wp-content/uploads/2025/03/1.webp",
      caption: "Sesi konseling ramah anak membantu mengenali rasa cemas dan melatih cara menenangkan diri.",
    },
    GeneralizedAnxietyDisorder: {
      url: "https://sunstonecounselors.com/wp-content/uploads/2025/03/1.webp",
      caption: "Pendampingan psikolog membantu anak mengelola kekhawatiran berlebihan agar lebih tenang menjalani hari.",
    },
    SeparationAnxietyDisorder: {
      url: "https://sunstonecounselors.com/wp-content/uploads/2025/03/1.webp",
      caption: "Latihan perpisahan bertahap dan dukungan emosional membangun rasa aman anak saat jauh dari orang tua.",
    },
    SocialAnxietyDisorder: {
      url: "https://sunstonecounselors.com/wp-content/uploads/2025/03/1.webp",
      caption: "Konseling bertahap membantu anak merasa lebih nyaman dan percaya diri saat berinteraksi dengan teman.",
    },
    SelectiveMutism: {
      url: "https://sunstonecounselors.com/wp-content/uploads/2025/03/1.webp",
      caption: "Pendekatan lembut tanpa paksaan membantu anak berani berkomunikasi di lingkungan baru secara bertahap.",
    },
    SpecificPhobia: {
      url: "https://sunstonecounselors.com/wp-content/uploads/2025/03/1.webp",
      caption: "Terapi perilaku kognitif membantu anak mengatasi rasa takut berlebih pada objek atau situasi tertentu.",
    },
    OCD: {
      url: "https://sunstonecounselors.com/wp-content/uploads/2025/03/1.webp",
      caption: "Terapi perilaku membantu anak mengurangi pikiran berulang dan kebiasaan kompulsif secara bertahap.",
    },
    PTSD: {
      url: "https://sunstonecounselors.com/wp-content/uploads/2025/03/1.webp",
      caption: "Pendampingan psikologis trauma membantu memulihkan rasa aman dan stabilitas emosi anak.",
    },

    Depression: {
      url: "https://counselingwellnesspgh.com/wp-content/uploads/2024/12/play-therapy-1170x780.png",
      caption: "Terapi bermain dan ruang bercerita yang aman membantu anak mengekspresikan perasaan sedih yang terpendam.",
    },
    BipolarDisorder: {
      url: "https://counselingwellnesspgh.com/wp-content/uploads/2024/12/play-therapy-1170x780.png",
      caption: "Dukungan psikologis dan rutinitas harian yang stabil membantu anak mengelola perubahan suasana hati.",
    },
    Schizophrenia: {
      url: "https://counselingwellnesspgh.com/wp-content/uploads/2024/12/play-therapy-1170x780.png",
      caption: "Pendampingan psikiatri anak dan dukungan keluarga menjaga ketenangan serta fungsi keseharian anak.",
    },

    OppositionalDefiantDisorder: {
      url: "https://media.post.rvohealth.io/wp-content/uploads/sites/4/2022/01/mother-daughter-therapy-session-male-psychologist-play-1296x728-header-1-1024x575.jpg",
      caption: "Konseling keluarga dan pola asuh positif membantu anak belajar mengelola emosi dan bekerja sama.",
    },
    ConductDisorder: {
      url: "https://media.post.rvohealth.io/wp-content/uploads/sites/4/2022/01/mother-daughter-therapy-session-male-psychologist-play-1296x728-header-1-1024x575.jpg",
      caption: "Intervensi perilaku terpadu bersama orang tua membantu membangun empati dan pengendalian diri anak.",
    },

    EatingDisorder: {
      url: "https://smartkidschildcare.com/wp-content/uploads/2020/06/health-eating-nutrition-kids.jpg",
      caption: "Pendampingan gizi dan psikologis membangun hubungan yang sehat serta nyaman antara anak dan makanan.",
    },
    AnorexiaNervosa: {
      url: "https://smartkidschildcare.com/wp-content/uploads/2020/06/health-eating-nutrition-kids.jpg",
      caption: "Pemulihan nutrisi bertahap dan dukungan keluarga membantu mengembalikan kesehatan fisik serta citra diri anak.",
    },
    BulimiaNervosa: {
      url: "https://smartkidschildcare.com/wp-content/uploads/2020/06/health-eating-nutrition-kids.jpg",
      caption: "Konseling perilaku dan pola makan teratur membantu anak menghentikan siklus makan berlebih.",
    },
    BingeEatingDisorder: {
      url: "https://smartkidschildcare.com/wp-content/uploads/2020/06/health-eating-nutrition-kids.jpg",
      caption: "Edukasi gizi seimbang dan pengelolaan emosi membantu anak mengenali sinyal lapar dan kenyang alami.",
    },
    ARFID: {
      url: "https://smartkidschildcare.com/wp-content/uploads/2020/06/health-eating-nutrition-kids.jpg",
      caption: "Pengenalan tekstur dan rasa makanan secara perlahan tanpa paksaan membantu memperluas variasi makan anak.",
    },



  };

  const params = new URLSearchParams(window.location.search);
  const condId = params.get("id") || "TouretteSyndrome";
  const bodyEl = document.getElementById("conditionBody");

  function renderListCard(title, eyebrow, items) {
    if (!items || !items.length) return "";
    return `
      <article class="detail-box">
        <div class="eyebrow">${escapeHtml(eyebrow)}</div>
        <h3>${escapeHtml(title)}</h3>
        <ul>${items.map((i) => `<li>${escapeHtml(i)}</li>`).join("")}</ul>
      </article>
    `;
  }

  try {
    const res = await apiGet(`/api/conditions/${encodeURIComponent(condId)}`);
    const c = res.condition;

    document.title = `${c.label} — LangkahDini`;
    document.getElementById("bcName").textContent = c.label;
    document.getElementById("condTitle").textContent = c.label;
    document.getElementById("condAlias").textContent = (c.alt_labels || []).length
      ? `Nama lain / istilah Indonesia: ${c.alt_labels.join(" · ")}`
      : "";
    document.getElementById("condDefinition").textContent = c.definition || "Definisi belum tersedia.";

    // Badges
    const badges = [];
    if (c.urgency) badges.push(urgencyBadgeHtml(c.urgency, `Urgensi Bawaan: ${c.urgency}`));
    (c.legal_categories || []).forEach((lg) => badges.push(`<span class="chip blue">UU 8/2016: ${escapeHtml(lg)}</span>`));
    if (c.evidence_level) badges.push(`<span class="chip green">Evidence: ${escapeHtml(c.evidence_level)}</span>`);
    (c.external_codes || []).forEach((x) => badges.push(`<span class="chip accent">${escapeHtml(x)}</span>`));
    document.getElementById("heroBadges").innerHTML = badges.join("");

    if (c.golden_period_note) {
      document.getElementById("goldenWrap").innerHTML =
        `<div class="golden-box"><span class="inline-icon-text">${iconHtml("clock")} <strong>Periode Emas Intervensi:</strong></span> ${escapeHtml(c.golden_period_note)}</div>`;
    }

    const rawMedia = CONDITION_IMAGES[c.id];
    const media = typeof rawMedia === "string" ? { url: rawMedia, caption: "" } : rawMedia;
    const mediaEl = document.getElementById("condMediaWrap");
    if (media && media.url && mediaEl) {
      mediaEl.innerHTML = `
        <figure class="cond-media-card">
          <img src="${escapeHtml(media.url)}" alt="${escapeHtml(c.label)}" referrerpolicy="no-referrer"
               onerror="console.warn('Gagal memuat gambar:', this.src); this.closest('#condMediaWrap').style.display='none'">
          ${media.caption ? `<figcaption>${escapeHtml(media.caption)}</figcaption>` : ""}
        </figure>
      `;
      mediaEl.style.display = "block";
    }

    const cp = c.care_pathway || {};

    // External links (EBI OLS4 DOID/HPO)
    const linksHtml = (c.external_links || []).length
      ? `
        <article class="detail-box" style="margin-bottom:20px">
          <div class="eyebrow">Alignment Knowledge Base Eksternal (Linked Data)</div>
          <h3>Tautan Standar Internasional (EBI OLS4 &amp; WHO ICF)</h3>
          <div class="chip-list">
            ${(c.external_codes || []).map((x) => `<span class="chip accent">${escapeHtml(x)}</span>`).join("")}
          </div>
          <ul style="margin-top:10px">
            ${(c.external_links || []).map((u) => `<li><a href="${escapeHtml(u)}" target="_blank" rel="noopener" style="color:var(--blue-800);text-decoration:underline">${escapeHtml(u)} ↗</a></li>`).join("")}
          </ul>
        </article>`
      : "";

    // Signs section
    const coreHtml = (c.core_signs || []).length
      ? c.core_signs.map((s) => `<li><b>${escapeHtml(s.code)}</b>${s.is_red_flag ? ' <span class="mini-tag red">Red Flag</span>' : ""}: ${escapeHtml(s.definition)}</li>`).join("")
      : `<li>Tidak ada ciri inti langsung (lihat subkelas spesifiknya).</li>`;
    const suppHtml = (c.supporting_signs || []).length
      ? c.supporting_signs.map((s) => `<li><b>${escapeHtml(s.code)}</b>${s.is_red_flag ? ' <span class="mini-tag red">Red Flag</span>' : ""}: ${escapeHtml(s.definition)}</li>`).join("")
      : `<li>Tidak ada ciri pendukung langsung.</li>`;

    // DDx & Comorbidities
    const ddxHtml = (c.differential_diagnoses || []).length
      ? c.differential_diagnoses
          .map((d) => `<li><a href="condition.html?id=${encodeURIComponent(d.id)}" style="font-weight:700;color:var(--blue-900);text-decoration:underline">${escapeHtml(d.label)}</a> — ${escapeHtml(d.definition || "")}</li>`)
          .join("")
      : `<li>Belum ada catatan diagnosis banding khusus.</li>`;
    const comorbHtml = (c.comorbidities || []).length
      ? c.comorbidities
          .map((d) => `<li><a href="condition.html?id=${encodeURIComponent(d.id)}" style="font-weight:700;color:var(--blue-900);text-decoration:underline">${escapeHtml(d.label)}</a> — ${escapeHtml(d.definition || "")}</li>`)
          .join("")
      : `<li>Belum ada catatan komorbiditas khusus.</li>`;

    const isParentCategory = c.total_signs === 0 && (c.subconditions || []).length > 0;
    const signsOrSubsHtml = isParentCategory
      ? `
        <div class="section-head" style="margin-bottom:14px">
          <div class="eyebrow">Kategori Pengelompokan (${c.subconditions.length} Sub-Kondisi)</div>
          <h2 style="font-size:26px">Kondisi Spesifik di Bawah Kategori Ini</h2>
          <p style="margin-top:6px;color:var(--muted)">Kategori ini merupakan kelompok induk. Pilih salah satu kondisi spesifik di bawah ini untuk melihat gejala utama, gejala penyerta, dan panduan lengkapnya.</p>
        </div>
        <div class="detail-grid" style="margin-bottom:28px">
          ${c.subconditions
            .map(
              (sub) => `
              <article class="detail-box">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:6px">
                  <span class="chip blue">${sub.sign_count ? `${sub.sign_count} ciri klinis` : "Sub-kategori"}</span>
                </div>
                <h3><a href="condition.html?id=${encodeURIComponent(sub.id)}" style="color:var(--blue-900);text-decoration:underline">${escapeHtml(sub.label)}</a></h3>
                <p style="font-size:14px;color:var(--ink-soft);margin-top:6px">${escapeHtml(sub.definition || "Klik untuk melihat profil kondisi ini.")}</p>
                <div style="margin-top:10px">
                  <a class="text-link" href="condition.html?id=${encodeURIComponent(sub.id)}">Buka detail kondisi →</a>
                </div>
              </article>
            `
            )
            .join("")}
        </div>
      `
      : `
        <div class="section-head" style="margin-bottom:14px">
          <div class="eyebrow">Karakteristik Klinis (${c.total_signs} Ciri Terpetakan)</div>
          <h2 style="font-size:26px">Ciri Inti &amp; Ciri Pendukung</h2>
        </div>
        <div class="detail-grid" style="margin-bottom:28px">
          <article class="detail-box">
            <span class="chip green">Ciri Inti (hasCoreSign · ${c.core_signs.length})</span>
            <h3 style="margin-top:8px">Gejala Utama</h3>
            <ul>${coreHtml}</ul>
          </article>
          <article class="detail-box">
            <span class="chip">Ciri Pendukung (hasSupportingSign · ${c.supporting_signs.length})</span>
            <h3 style="margin-top:8px">Gejala Penyerta</h3>
            <ul>${suppHtml}</ul>
          </article>
        </div>
      `;

    bodyEl.innerHTML = `
      ${linksHtml}

      ${signsOrSubsHtml}

      <div class="section-head" style="margin-bottom:14px">
        <div class="eyebrow">Alur Penanganan (Pewarisan Ontologi rdfs:subClassOf*)</div>
        <h2 style="font-size:26px">Pemeriksaan, Profesional, Terapi &amp; Dukungan</h2>
      </div>
      <div class="detail-grid" style="margin-bottom:28px">
        ${renderListCard("Instrumen Skrining Awal", "screenedBy", cp.screening_instruments)}
        ${renderListCard("Instrumen Diagnosis Klinis", "diagnosedBy", cp.diagnostic_instruments)}
        ${renderListCard("Dokter & Profesional Terkait", "handledBy", cp.professionals)}
        ${renderListCard("Manajemen & Penanganan Medis", "managedBy", cp.management_approaches)}
        ${renderListCard("Terapi & Intervensi", "treatedBy", cp.therapies)}
        ${renderListCard("Dukungan Pendidikan & Sekolah", "hasEducationSupport", cp.education_supports)}
        ${renderListCard("Alat Bantu (Assistive Tech)", "usesAssistiveTech", cp.assistive_technologies)}
        ${renderListCard("Faktor Risiko Terkait", "hasRiskFactor", cp.risk_factors)}
        ${renderListCard("Domain Perkembangan Terdampak", "affectsDomain", cp.affected_domains)}
        ${renderListCard("Tantangan Umum", "facesChallenge", cp.challenges)}
      </div>

      <div class="section-head" style="margin-bottom:14px">
        <div class="eyebrow">Penalaran Klinis Lanjutan</div>
        <h2 style="font-size:26px">Diagnosis Banding &amp; Komorbiditas</h2>
      </div>
      <div class="detail-grid">
        <article class="detail-box">
          <div class="eyebrow">hasDifferentialDiagnosis</div>
          <h3>Diagnosis Banding (Perlu Disingkirkan)</h3>
          <ul>${ddxHtml}</ul>
        </article>
        <article class="detail-box">
          <div class="eyebrow">hasComorbidity &amp; Role Chain</div>
          <h3>Komorbiditas (Sering Menyertai)</h3>
          <ul>${comorbHtml}</ul>
        </article>
      </div>

      <div class="form-actions" style="margin-top:28px">
        <a class="btn outline" href="library.html">← Kembali ke Pustaka Kondisi</a>
        <a class="btn" href="profile.html">Lakukan Skrining untuk Anak Anda →</a>
      </div>
    `;
    refreshIcons();
  } catch (err) {
    bodyEl.innerHTML = `
      <div class="empty-state" style="color:#b42318">
        <h3>Kondisi "${escapeHtml(condId)}" tidak dapat dimuat</h3>
        <p>${escapeHtml(err.message)}</p>
        <a class="btn outline" href="library.html">← Kembali ke Pustaka</a>
      </div>
    `;
  }
})();
