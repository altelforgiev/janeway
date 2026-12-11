/* Readers map UI: year tabs (everyone) + extended analytics panel (editors).
 *
 * Talks to the server only through window.BTEGeoMap, which index.html defines
 * (load(params) -> Promise, selected() -> country code). The server decides
 * what the payload contains: this file never hides data that was delivered,
 * it only renders what the API chose to send (payload.staff === true).
 * All text is inserted with textContent; no innerHTML with server data.
 */
(function () {
    "use strict";

    var I18N = {
        en: {
            all_short: "All", all_long: "All time", year_label: "Year",
            method: "Unique visitors (by IP address) in the selected period. Bots, VPN/proxy/hosting traffic and privacy relays are not counted. Countries with fewer than {min} visitors are grouped as “Other” ({n} countries, {s} visitors). Statistics have been collected since {since}. Contains GeoLite2 data created by MaxMind (maxmind.com).",
            method_all: "Unique visitors (by IP address) over all time.",
            title: "Extended analytics", only_editors: "visible to editors only; IP addresses are never shown",
            source: "Source", src_visits: "Site visitors", src_reads: "Article reads",
            unit: "Count", u_readers: "Unique readers", u_visits: "Visits", u_events: "Events",
            month: "Month", whole_year: "Whole period", all_months: "All months", months: ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
            network: "Network type", page: "Page", article: "Article", all: "All", all_articles: "All articles",
            type: "Type", format: "Format", t_view: "View", t_download: "Download",
            sessions: "Only cookie sessions", diag: "Include bots, VPN/hosting, relays (diagnostics)",
            n_education: "University / research", n_mobile: "Mobile operator", n_isp: "Internet provider", n_other: "Other / unknown",
            n_bot: "Bots", n_hosting_vpn: "VPN / hosting", n_relay: "Privacy relay / CDN", n_legacy: "Old records (no flags)",
            p_home: "Home", p_article: "Articles", p_issue: "Issues", p_info: "Info pages", p_account: "Account", p_other: "Other",
            cities: "Cities", orgs: "Organizations (network operators)", networks: "Network types", pages: "Pages",
            articles: "Articles", types: "Access type", formats: "Formats", countries: "Countries",
            total: "Total", period: "Period", since: "Data since", excluded: "Not counted (non-human or unreliable)",
            country_filter: "Tables filtered by country", reset: "Reset", filters_on: "filters applied",
            no_data: "No data for this selection", err: "Could not load data"
        },
        ru: {
            all_short: "Всё", all_long: "За всё время", year_label: "Год",
            method: "Уникальные посетители (по IP-адресу) за выбранный период. Боты, трафик через VPN/прокси/хостинг и приватные релеи не учитываются. Страны, где меньше {min} посетителей, объединены в «Другие» ({n} стран, {s} посетителей). Статистика ведётся с {since}. Содержит данные GeoLite2, созданные MaxMind (maxmind.com).",
            method_all: "Уникальные посетители (по IP-адресу) за всё время.",
            title: "Расширенная аналитика", only_editors: "видна только редакторам; IP-адреса не показываются никому",
            source: "Источник", src_visits: "Посетители сайта", src_reads: "Чтения статей",
            unit: "Считать", u_readers: "Уникальные читатели", u_visits: "Визиты", u_events: "События",
            month: "Месяц", whole_year: "Весь период", all_months: "Все месяцы", months: ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь", "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"],
            network: "Тип сети", page: "Страница", article: "Статья", all: "Все", all_articles: "Все статьи",
            type: "Тип", format: "Формат", t_view: "Просмотр", t_download: "Скачивание",
            sessions: "Только сессии с cookie", diag: "Показать ботов, VPN/хостинг, релеи (диагностика)",
            n_education: "Университет / наука", n_mobile: "Мобильный оператор", n_isp: "Интернет-провайдер", n_other: "Прочее / не определено",
            n_bot: "Боты", n_hosting_vpn: "VPN / хостинг", n_relay: "Приватный релей / CDN", n_legacy: "Старые записи (без флагов)",
            p_home: "Главная", p_article: "Статьи", p_issue: "Выпуски", p_info: "Инфо-страницы", p_account: "Аккаунт", p_other: "Прочее",
            cities: "Города", orgs: "Организации (операторы сети)", networks: "Типы сетей", pages: "Страницы",
            articles: "Статьи", types: "Тип доступа", formats: "Форматы", countries: "Страны",
            total: "Всего", period: "Период", since: "Данные с", excluded: "Не учтено (не люди или недостоверно)",
            country_filter: "Таблицы отфильтрованы по стране", reset: "Сбросить", filters_on: "фильтры применены",
            no_data: "Нет данных для выбранных условий", err: "Не удалось загрузить данные"
        },
        kk: {
            all_short: "Барлығы", all_long: "Барлық уақыт", year_label: "Жыл",
            method: "Таңдалған кезеңдегі бірегей келушілер (IP мекенжайы бойынша). Боттар, VPN/прокси/хостинг трафигі және құпиялылық релелері есепке алынбайды. {min}-тен аз келушісі бар елдер «Басқа» санатына біріктірілген ({n} ел, {s} келуші). Статистика {since} бастап жүргізіледі. MaxMind жасаған GeoLite2 деректері бар (maxmind.com).",
            method_all: "Барлық уақыттағы бірегей келушілер (IP мекенжайы бойынша).",
            title: "Кеңейтілген аналитика", only_editors: "тек редакторларға көрінеді; IP мекенжайлары ешкімге көрсетілмейді",
            source: "Дереккөз", src_visits: "Сайт келушілері", src_reads: "Мақала оқулары",
            unit: "Есептеу", u_readers: "Бірегей оқырмандар", u_visits: "Кірулер", u_events: "Оқиғалар",
            month: "Ай", whole_year: "Бүкіл кезең", all_months: "Барлық айлар", months: ["Қаңтар", "Ақпан", "Наурыз", "Сәуір", "Мамыр", "Маусым", "Шілде", "Тамыз", "Қыркүйек", "Қазан", "Қараша", "Желтоқсан"],
            network: "Желі түрі", page: "Бет", article: "Мақала", all: "Барлығы", all_articles: "Барлық мақалалар",
            type: "Түрі", format: "Пішім", t_view: "Қарау", t_download: "Жүктеу",
            sessions: "Тек cookie-сессиялар", diag: "Боттарды, VPN/хостингті, релелерді қосу (диагностика)",
            n_education: "Университет / ғылым", n_mobile: "Ұялы байланыс операторы", n_isp: "Интернет-провайдер", n_other: "Басқа / анықталмаған",
            n_bot: "Боттар", n_hosting_vpn: "VPN / хостинг", n_relay: "Құпиялылық релесі / CDN", n_legacy: "Ескі жазбалар (белгісіз)",
            p_home: "Басты бет", p_article: "Мақалалар", p_issue: "Шығарылымдар", p_info: "Ақпараттық беттер", p_account: "Аккаунт", p_other: "Басқа",
            cities: "Қалалар", orgs: "Ұйымдар (желі операторлары)", networks: "Желі түрлері", pages: "Беттер",
            articles: "Мақалалар", types: "Қолжетімділік түрі", formats: "Пішімдер", countries: "Елдер",
            total: "Барлығы", period: "Кезең", since: "Деректер басталған күн", excluded: "Есепке алынбады (адам емес немесе сенімсіз)",
            country_filter: "Кестелер ел бойынша сүзілген", reset: "Тастау", filters_on: "сүзгілер қолданылған",
            no_data: "Таңдау бойынша деректер жоқ", err: "Деректерді жүктеу мүмкін болмады"
        }
    };

    var container = document.getElementById("journal-world-map");
    var lang = ((container && container.getAttribute("data-lang")) || document.documentElement.lang || "en").slice(0, 2).toLowerCase();
    var L = I18N[lang] || I18N.en;
    var t = function (k) { return L[k] !== undefined ? L[k] : (I18N.en[k] !== undefined ? I18N.en[k] : k); };
    var fmt = function (s, v) { return String(s).replace(/\{(\w+)\}/g, function (_, k) { return v[k] !== undefined ? v[k] : ""; }); };

    var state = { year: "all", staff: false, built: false, expanded: false, stale: false, articles: {}, last: null };
    var els = {};

    function el(tag, cls, text) {
        var e = document.createElement(tag);
        if (cls) e.className = cls;
        if (text !== undefined && text !== null) e.textContent = text;
        return e;
    }
    function countryName(code) {
        try { return new Intl.DisplayNames([lang, "en"], { type: "region" }).of(code) || code; } catch (e) { return code; }
    }
    function num(n) { try { return Number(n).toLocaleString(lang); } catch (e) { return String(n); } }

    /* ---------- period helpers (year tabs + staff Year/Month selectors share state.year) ---------- */
    function monthLabel(y, m) {
        var names = L.months || I18N.en.months;   // fixed names: does not depend on the browser's ICU data
        return (names[m - 1] || String(m)) + " " + y;
    }
    /* months that can have data in `year`: from the first data month to the current month (whole year for past/future years) */
    function monthsFor(year) {
        if (String(year) === "all") return [];
        var y = Number(year), from = 1, to = 12, now = new Date();
        var since = state.last && state.last.since ? String(state.last.since).split("-") : null;
        if (since && Number(since[0]) === y) from = Math.max(1, Number(since[1]) || 1);
        if (y === now.getFullYear()) to = now.getMonth() + 1;
        if (to < from) to = from;
        var out = [];
        for (var m = from; m <= to; m++) out.push(m);
        return out;
    }
    function fillMonths(keep) {
        if (!els.month) return;
        var cur = keep ? els.month.value : "";
        var opts = [["", t("all_months")]];
        monthsFor(state.year).forEach(function (m) { opts.push([String(m), monthLabel(state.year, m)]); });
        setOptions(els.month, opts);
        els.month.value = opts.some(function (o) { return o[0] === cur; }) ? cur : "";
        els.month.disabled = String(state.year) === "all";
    }
    function fillYears(payload) {
        if (!els.year) return;
        var opts = [["all", t("all_long")]];
        (payload.years || []).slice().reverse().forEach(function (y) { opts.push([String(y), String(y)]); });
        setOptions(els.year, opts);
        els.year.value = String(state.year);
    }
    function setYear(y) {
        state.year = String(y);
        if (els.year) els.year.value = state.year;
        fillMonths(false);   // a new year always starts with "all months"
    }

    /* ---------- year tabs ---------- */
    function renderYearTabs(payload) {
        var box = document.getElementById("map-year-tabs");
        if (!box) return;
        var years = (payload.years || []).map(String).concat(["all"]);
        box.textContent = "";
        years.forEach(function (y) {
            var b = el("button", "map-period-btn", y === "all" ? t("all_short") : y);
            b.type = "button";
            b.setAttribute("data-year", y);
            var active = String(state.year) === y;
            b.className = "map-period-btn" + (active ? " active" : "");
            b.setAttribute("aria-pressed", active ? "true" : "false");
            b.setAttribute("aria-label", (y === "all" ? t("all_long") : t("year_label") + " " + y));
            b.title = y === "all" ? t("all_long") : t("year_label") + " " + y;
            b.addEventListener("click", function () {
                if (String(state.year) === y) return;
                setYear(y);
                reload();
            });
            box.appendChild(b);
        });
    }

    function renderMethod(payload) {
        var p = document.getElementById("map-method");
        if (!p) return;
        if (payload.staff) { p.textContent = ""; p.hidden = true; return; }
        p.hidden = false;
        var other = payload.other || { countries: 0, readers: 0 };
        var since = payload.since ? new Date(payload.since + "T00:00:00").toLocaleDateString(lang) : "";
        if (state.year === "all" && !other.countries && !since) { p.textContent = t("method_all"); return; }
        p.textContent = fmt(t("method"), { min: payload.min_count || 5, n: other.countries, s: other.readers, since: since });
    }

    /* ---------- editor panel ---------- */
    var NETS = ["education", "mobile", "isp", "other"];
    var PAGES = ["home", "article", "issue", "info", "account", "other"];

    function mkSelect(id, label, groupSrc) {
        var wrap = el("div", "geo-field");
        if (groupSrc) wrap.setAttribute("data-src", groupSrc);
        var lab = el("label", null, label);
        lab.setAttribute("for", id);
        var sel = el("select");
        sel.id = id;
        wrap.appendChild(lab);
        wrap.appendChild(sel);
        return { wrap: wrap, sel: sel };
    }
    function setOptions(sel, opts, keep) {
        var cur = keep ? sel.value : "";
        sel.textContent = "";
        opts.forEach(function (o) {
            var op = el("option", null, o[1]);
            op.value = o[0];
            sel.appendChild(op);
        });
        if (keep && opts.some(function (o) { return o[0] === cur; })) sel.value = cur;
    }

    /* Collapsible shell: the panel is collapsed on every page load; the heavy part (controls + 6 tables)
     * is built from the payload already received only on the first expand. */
    function ensureShell() {
        var host = document.getElementById("map-staff-panel");
        if (!host) return null;
        if (!els.body) {
            host.textContent = "";
            var h = el("h3", "geo-head");
            var btn = el("button", "geo-toggle");
            btn.type = "button";
            btn.id = "map-staff-toggle";
            btn.setAttribute("aria-expanded", "false");
            btn.setAttribute("aria-controls", "map-staff-body");
            els.toggleLabel = el("span", "geo-toggle-label", t("title"));
            els.flag = el("span", "geo-toggle-flag"); els.flag.hidden = true;
            btn.appendChild(els.toggleLabel); btn.appendChild(els.flag); btn.appendChild(el("span", "geo-chevron"));
            btn.lastChild.setAttribute("aria-hidden", "true");
            btn.addEventListener("click", function () { setExpanded(!state.expanded); });
            h.appendChild(btn);
            var body = el("div", "geo-body");
            body.id = "map-staff-body";
            body.setAttribute("role", "region");
            body.setAttribute("aria-labelledby", "map-staff-toggle");
            body.hidden = true;
            host.appendChild(h); host.appendChild(body);
            els.toggle = btn; els.body = body;
        }
        return els.body;
    }

    function setExpanded(on) {
        state.expanded = !!on;
        ensureShell();
        els.toggle.setAttribute("aria-expanded", on ? "true" : "false");
        els.body.hidden = !on;
        document.getElementById("map-staff-panel").classList.toggle("is-open", !!on);
        if (on && state.last && state.last.staff && (state.stale || !state.built)) {
            state.stale = false;
            renderPanel(state.last);
        }
        updateFlag();
    }

    function updateFlag() {
        if (!els.flag) return;
        var sp = staffParams(), on = false;
        Object.keys(sp).forEach(function (k) {
            if (!((k === "source" && sp[k] === "visits") || (k === "unit" && sp[k] === "readers"))) on = true;
        });
        els.flag.hidden = !on;
        els.flag.textContent = on ? "· " + t("filters_on") : "";
    }

    function buildPanel() {
        var panel = ensureShell();
        if (!panel) return;
        panel.textContent = "";
        panel.appendChild(el("p", "geo-sub", t("only_editors")));

        var controls = el("div", "geo-controls");
        controls.setAttribute("role", "group");
        controls.setAttribute("aria-label", t("title"));

        var src = mkSelect("geo-source", t("source"));
        setOptions(src.sel, [["visits", t("src_visits")], ["reads", t("src_reads")]]);
        var unit = mkSelect("geo-unit", t("unit"));
        var year = mkSelect("geo-year", t("year_label"));
        var month = mkSelect("geo-month", t("month"));
        var net = mkSelect("geo-network", t("network"), "visits");
        setOptions(net.sel, [["", t("all")]].concat(NETS.map(function (n) { return [n, t("n_" + n)]; })));
        var page = mkSelect("geo-page", t("page"), "visits");
        setOptions(page.sel, [["", t("all")]].concat(PAGES.map(function (p) { return [p, t("p_" + p)]; })));
        var typ = mkSelect("geo-type", t("type"), "reads");
        setOptions(typ.sel, [["", t("all")], ["view", t("t_view")], ["download", t("t_download")]]);
        var fm = mkSelect("geo-fmt", t("format"), "reads");
        setOptions(fm.sel, [["", t("all")], ["pdf", "PDF"], ["xml", "XML"], ["html", "HTML"], ["other", t("p_other")]]);
        var art = mkSelect("geo-article", t("article"));

        [src, unit, year, month, net, page, typ, fm, art].forEach(function (c) { controls.appendChild(c.wrap); });

        var sess = el("label", "geo-check");
        sess.setAttribute("data-src", "reads");
        var sessCb = el("input"); sessCb.type = "checkbox"; sessCb.id = "geo-session";
        sess.appendChild(sessCb); sess.appendChild(document.createTextNode(t("sessions")));
        var diag = el("label", "geo-check");
        diag.setAttribute("data-src", "visits");
        var diagCb = el("input"); diagCb.type = "checkbox"; diagCb.id = "geo-quality";
        diag.appendChild(diagCb); diag.appendChild(document.createTextNode(t("diag")));
        controls.appendChild(sess); controls.appendChild(diag);
        panel.appendChild(controls);

        els.summary = el("p", "geo-summary"); els.summary.setAttribute("aria-live", "polite");
        els.note = el("p", "geo-country-note"); els.note.hidden = true;
        els.tables = el("div", "geo-tables");
        panel.appendChild(els.summary); panel.appendChild(els.note); panel.appendChild(els.tables);
        els.source = src.sel; els.unit = unit.sel; els.year = year.sel; els.month = month.sel; els.network = net.sel; els.pageSel = page.sel;
        els.type = typ.sel; els.fmt = fm.sel; els.article = art.sel; els.session = sessCb; els.quality = diagCb;
        els.controls = controls;

        syncSourceUi(true);
        fillYears(state.last || {});
        fillMonths(false);
        [els.source, els.unit, els.year, els.month, els.network, els.pageSel, els.type, els.fmt, els.article].forEach(function (s) {
            s.addEventListener("change", function () {
                if (s === els.source) syncSourceUi(false);
                if (s === els.year) setYear(els.year.value);
                reload();
            });
        });
        els.session.addEventListener("change", reload);
        els.quality.addEventListener("change", reload);
        state.built = true;
    }

    function syncSourceUi(first) {
        var reads = els.source.value === "reads";
        setOptions(els.unit, reads
            ? [["readers", t("u_readers")], ["events", t("u_events")]]
            : [["readers", t("u_readers")], ["visits", t("u_visits")]], !first);
        Array.prototype.forEach.call(els.controls.querySelectorAll("[data-src]"), function (n) {
            n.hidden = n.getAttribute("data-src") !== (reads ? "reads" : "visits");
        });
        if (!first) {
            els.network.value = ""; els.pageSel.value = ""; els.type.value = ""; els.fmt.value = "";
            els.session.checked = false; els.quality.checked = false;
        }
    }

    function staffParams() {
        var p = {};
        if (!state.built) return p;
        p.source = els.source.value;
        p.unit = els.unit.value;
        if (els.month.value && String(state.year) !== "all") p.month = els.month.value;
        if (els.article.value) p.article = els.article.value;
        if (p.source === "reads") {
            if (els.type.value) p.type = els.type.value;
            if (els.fmt.value) p.fmt = els.fmt.value;
            if (els.session.checked) p.session = "1";
        } else {
            if (els.network.value) p.network = els.network.value;
            if (els.pageSel.value) p.page = els.pageSel.value;
            if (els.quality.checked) p.quality = "all";
        }
        var sel = window.BTEGeoMap && window.BTEGeoMap.selected();
        if (sel) p.country = sel;
        return p;
    }

    function updateArticleOptions(payload) {
        var arts = (payload.tables && payload.tables.articles) || [];
        arts.forEach(function (a) { state.articles[a.id] = a.title || ("#" + a.id); });
        var cur = els.article.value;
        var opts = [["", t("all_articles")]];
        Object.keys(state.articles).sort(function (a, b) { return a - b; }).forEach(function (id) {
            var title = state.articles[id];
            if (title.length > 70) title = title.slice(0, 67) + "…";
            opts.push([id, "#" + id + " " + title]);
        });
        setOptions(els.article, opts);
        els.article.value = cur;
    }

    function tableBlock(title, rows) {
        var box = el("div", "geo-table");
        box.appendChild(el("h4", null, title));
        if (!rows.length) { box.appendChild(el("p", "geo-empty", t("no_data"))); return box; }
        var max = Math.max.apply(null, rows.map(function (r) { return r.count; })) || 1;
        var ol = el("ol");
        rows.forEach(function (r) {
            var li = el("li", "geo-row");
            var name = el("span", "geo-name", r.name);
            if (r.badge) name.appendChild(el("span", "geo-badge", r.badge));
            li.appendChild(name);
            li.appendChild(el("span", "geo-num", num(r.count)));
            var bar = el("span", "geo-bar"); var fill = el("i");
            fill.style.width = Math.max(3, Math.round(r.count / max * 100)) + "%";
            bar.appendChild(fill); li.appendChild(bar);
            ol.appendChild(li);
        });
        box.appendChild(ol);
        return box;
    }
    function dictRows(d, labeler) {
        return Object.keys(d || {}).map(function (k) { return { name: labeler(k), count: d[k] }; })
            .filter(function (r) { return r.count > 0; })
            .sort(function (a, b) { return b.count - a.count; });
    }

    function renderPanel(payload) {
        if (!state.built) buildPanel();
        updateArticleOptions(payload);
        fillYears(payload);
        fillMonths(true);
        var tb = payload.tables || {};
        var unitLabel = { readers: t("u_readers"), visits: t("u_visits"), events: t("u_events") }[payload.unit] || "";
        var period = String(state.year) === "all" ? t("all_long") : String(state.year);
        if (els.month.value) period = els.month.options[els.month.selectedIndex].text;
        var parts = [];
        var s1 = el("strong", null, t("total") + ": " + num(payload.total || 0));
        els.summary.textContent = "";
        els.summary.appendChild(s1);
        els.summary.appendChild(document.createTextNode(" (" + unitLabel + ") · " + t("period") + ": " + period +
            (payload.since ? " · " + t("since") + ": " + new Date(payload.since + "T00:00:00").toLocaleDateString(lang) : "")));
        var ex = payload.excluded || {};
        Object.keys(ex).forEach(function (k) { if (ex[k]) parts.push(t("n_" + k) + ": " + num(ex[k])); });
        if (parts.length) {
            els.summary.appendChild(document.createElement("br"));
            els.summary.appendChild(document.createTextNode(t("excluded") + " — " + parts.join(", ")));
        }

        var sel = window.BTEGeoMap && window.BTEGeoMap.selected();
        els.note.textContent = "";
        els.note.hidden = !sel;
        if (sel) {
            els.note.appendChild(document.createTextNode(t("country_filter") + ": " + countryName(sel)));
            var btn = el("button", null, t("reset")); btn.type = "button";
            btn.addEventListener("click", function () {
                var r = document.getElementById("map-reset-btn");
                if (r) r.click();
            });
            els.note.appendChild(btn);
        }

        els.tables.textContent = "";
        var topCountries = Object.keys(payload.countries || {}).map(function (c) { return { name: countryName(c), count: payload.countries[c] }; })
            .sort(function (a, b) { return b.count - a.count; }).slice(0, 15);
        els.tables.appendChild(tableBlock(t("countries"), topCountries));
        if (payload.source === "reads") {
            els.tables.appendChild(tableBlock(t("types"), dictRows(tb.types, function (k) { return k === "view" ? t("t_view") : t("t_download"); })));
            els.tables.appendChild(tableBlock(t("formats"), dictRows(tb.formats, function (k) { return k === "other" ? t("p_other") : k.toUpperCase(); })));
            els.tables.appendChild(tableBlock(t("articles"), (tb.articles || []).slice(0, 15).map(function (a) { return { name: "#" + a.id + " " + a.title, count: a.count }; })));
            return;
        }
        els.tables.appendChild(tableBlock(t("cities"), (tb.cities || []).slice(0, 15).map(function (c) { return { name: c.name + ", " + c.country, count: c.count }; })));
        els.tables.appendChild(tableBlock(t("orgs"), (tb.organizations || []).slice(0, 15).map(function (o) {
            return { name: o.name, badge: t("n_" + o.type), count: o.count };
        })));
        els.tables.appendChild(tableBlock(t("networks"), dictRows(tb.networks, function (k) { return t("n_" + k); })));
        els.tables.appendChild(tableBlock(t("pages"), dictRows(tb.pages, function (k) { return t("p_" + k); })));
        els.tables.appendChild(tableBlock(t("articles"), (tb.articles || []).slice(0, 15).map(function (a) { return { name: "#" + a.id + " " + a.title, count: a.count }; })));
    }

    /* ---------- wiring ---------- */
    var pending = 0;
    function reload() {
        if (!window.BTEGeoMap) return;
        var params = { year: state.year };
        var sp = staffParams();
        Object.keys(sp).forEach(function (k) { params[k] = sp[k]; });
        var id = ++pending;
        window.BTEGeoMap.load(params).catch(function (e) {
            if (id === pending && els.summary) els.summary.textContent = t("err");
            if (window.console) console.error("Geo map:", e);
        });
    }

    function onPayload(payload) {
        if (!payload) return;
        state.last = payload;
        state.staff = !!payload.staff;
        renderYearTabs(payload);
        renderMethod(payload);
        var panel = document.getElementById("map-staff-panel");
        if (panel) {
            panel.hidden = !state.staff;
            if (state.staff) {
                ensureShell();
                if (state.expanded) renderPanel(payload); else state.stale = true;
                updateFlag();
            }
        }
    }

    document.addEventListener("bte-geo:ready", function (e) { onPayload(e.detail && e.detail.initial); });
    document.addEventListener("bte-geo:data", function (e) { onPayload(e.detail); });
    document.addEventListener("bte-geo:country", function () { if (state.staff) reload(); });
})();
