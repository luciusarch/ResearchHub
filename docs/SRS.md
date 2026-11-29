# Yazılım gereksinimleri

- **Kimlik ve erişim.** Başarılı girişte kısa ömürlü imzalı erişim belirteci alınır. Devre dışı hesap ve kapsam dışı kaynak erişimi reddedilir. Kimlik ve izin kapsamı her istekte çözülür.
- **Proje.** Yetkili yaratıcı proje, lider üyelik ve denetim olayını tek işlemde oluşturur. Görev ataması aktif üyeye yapılır. Durum geçişi ve atama hataları hiçbir kısmi kayıt bırakmaz.
- **Fırsat ve başvuru.** Açık fırsat ve geçerli zaman penceresi gerekir. Aynı proje/fırsat çifti tekrar gönderilemez. Atanmış değerlendirici kendi değerlendirmesini yazar. Sonuç sadece yayımlanmış değerlendirme verisine dayanır.
- **Bütçe.** Tek para birimli proje bütçesi kullanılır. Pozitif tutarlı masraf verilir, kapsamlı onaycı karar alır. Uygun bakiye, eşzamanlı denemelerde de negatif olamaz.
- **Okuma ve raporlar.** Kapsama göre filtrelenmiş sonuçlar, kararlı sıra ve sınırlı sayfa döner. Boş veri, ağ hatası, yetki hatası ve yüklenme ayrı durumlar olarak işlenir.
- **Gözlemevi.** Sunucu sabit rapor kimliğini tanır ve sınırlı, temizlenmiş metaveri döner. Kullanıcı girişi SQL metnine dönüşmez.
- **Kalite.** UTC sakla, kullanıcı saat diliminde göster. Para için decimal ve açık para birimi, API için sürümlü sözleşmeler kullan. Klavye ile erişim, sentetik test verisi ve tekrar üretilebilir ortam gereklidir. Performans hedefi ölçümden sonra kararlaştırılır.

Ayrıntılar [modüller](REQUIREMENTS.md), [yetkiler](SECURITY.md) ve [testler](TEST_PLAN.md) belgelerindedir.
