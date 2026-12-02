# RH-015 · Canlı araştırma paneli

Doğrulanan taban `4a3704268e1eaf5e963d391a7ce5225f2285df49`, RH-014 PR #26/#27 dahil. Taban 258 backend, 35 Vitest, dört Playwright ve 11 Node testi içerir. [Taban CI](https://github.com/luciusarch/ResearchHub/actions/runs/46888232990)

| Bölüm | Kaynak ve kapsam |
|---|---|
| Sayaç ve proje durumları | `get_dashboard_summary`. RLS görünür projeler ve açık görevler, başvuru penceresi için `v_active_opportunities`. |
| Proje ilerlemesi | `v_project_progress`, en çok beş proje, kimlik azalan sıra. Yetkili tam toplama ait. |
| Finans | `v_project_budget_summary`, para birimi grubu. Bakiye sunucuya ait, bekleyen ayrı. |
| Yaklaşan görevler | En çok beş görünür açık görev. Sunucu komut saati, ardından tarih ve kimlik artan sıra. |
| Fırsatlar | `list_opportunities`, yayımlanan kapsam, son tarihe ve kimliğe göre en çok üç satır. |
| Proje başlıkları | `get_project` ile özet satırlarına ait en çok 10 tekil kimlik. Başarısız okumada güvenli kimlik etiketi. |

Özetin SQL sorguları mevcut işlem sınırında birden çok komut kullanır. Panel görüntüleme ve manuel yenileme sunar. Özel veri RH-014 oturum nesli altında. Görev bağlantıları RH-017 proje kabuğuna, fırsat bağlantısı RH-016 modül kabuğuna gider. [API](CORE_API.md) · [Görünümler](DATABASE_VIEWS.md)
