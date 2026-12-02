/* Quellen-Prüfer: vergleicht eine Adresse mit den auf der Seite verlinkten Quellen.
   Läuft nur im Browser, die Eingabe wird nirgendwohin gesendet und die Adresse nicht aufgerufen.
   build.py fügt diese Datei in die Seite ein. Leak- und Download-Seiten gehören bewusst nicht in die Liste. */
(function () {
  var OFFICIAL = {
    'rockstargames.com': 'Rockstar Games', 'take2games.com': 'Take-Two Interactive',
    'sec.gov': 'US-Börsenaufsicht SEC', 'docs.github.com': 'GitHub'
  };
  var PLATFORMS = {
    'github.com': 'GitHub', 'x.com': 'X', 'youtube.com': 'YouTube', 'reddit.com': 'Reddit', 'discord.com': 'Discord',
    'discord.gg': 'Discord', 't.me': 'Telegram', 'tiktok.com': 'TikTok', 'instagram.com': 'Instagram',
    'facebook.com': 'Facebook', 'gitlab.com': 'GitLab'
  };
  var SHORT = ['bit.ly', 't.co', 'tinyurl.com', 'goo.gl', 'is.gd', 'cutt.ly', 'ow.ly', 'rb.gy', 'shorturl.at', 't.ly'];
  var FILE = /\.(?:exe|msi|zip|7z|rar|tar|gz|iso|bin|dll|bat|cmd|ps1|apk|torrent)$|\/downloads?(?:\/|$)/i;
  var GIT_FILE = /^\/[^/]+\/[^/]+\/(?:releases|archive|raw|zipball|tarball)(?:\/|$)/i;
  var GIT_HOSTS = ['raw.githubusercontent.com', 'codeload.github.com', 'objects.githubusercontent.com'];

  function has(obj, key) { return Object.prototype.hasOwnProperty.call(obj, key); }
  function under(host, domain) { return host === domain || host.slice(-domain.length - 1) === '.' + domain; }
  function plain(s) { return s.toLowerCase().replace(/[^a-z0-9]/g, ''); }

  function parse(input) {
    var t = String(input).trim().replace(/^[<"'„“]+|[>"'“”]+$/g, '');
    if (!t) return {error: 'Gib eine Adresse ein, zum Beispiel github.com/ProjectLeonida/mandy.'};
    if (/^magnet:/i.test(t)) return {magnet: true};
    if (!/^[a-z][a-z0-9+.-]*:\/\//i.test(t)) {
      if (/^(?:javascript|data|file|mailto|ftp|blob):/i.test(t)) return {error: 'Das ist keine Webadresse. Sie muss mit http:// oder https:// beginnen.'};
      t = 'https://' + t.replace(/^\/+/, '');
    }
    var u;
    try { u = new URL(t); } catch (err) { return {error: 'Diese Adresse ist nicht lesbar. Kopiere sie am besten direkt aus der Adresszeile.'}; }
    if (u.protocol !== 'https:' && u.protocol !== 'http:') return {error: 'Das ist keine Webadresse. Sie muss mit http:// oder https:// beginnen.'};
    var real = u.hostname.toLowerCase().replace(/\.$/, '');
    if (real.indexOf('.') < 1) return {error: 'In der Adresse fehlt die Endung, zum Beispiel .com oder .de.'};
    var host = real.replace(/^(?:www|m|mobile|old)\./, '');
    var path = u.pathname.replace(/\/{2,}/g, '/').replace(/\/+$/, '');
    if (host === 'twitter.com') host = 'x.com';
    if (host === 'youtu.be') { host = 'youtube.com'; path = '/watch?v=' + path.slice(1); }
    else if (host === 'youtube.com' && path === '/watch') path += '?v=' + (u.searchParams.get('v') || '');
    var file = path;
    try { file = decodeURIComponent(path); } catch (err) { /* Pfad bleibt, wie er ist */ }
    return {host: host, real: real, path: path, file: file, key: (host + path).toLowerCase(), disguised: !!(u.username || u.password),
      odd: u.port !== '' || /%(?:2f|5c|00)/i.test(u.pathname)};
  }

  function repoOf(p) {
    var m = /^\/([^/]+)\/([^/]+)/.exec(p.path);
    return p.host === 'github.com' && m ? (m[1] + '/' + m[2].replace(/\.git$/i, '')).toLowerCase() : '';
  }

  function create(data) {
    var exact = {}, repos = {}, owners = {}, media = {}, blocked = {}, names = [];
    data.sources.forEach(function (s) {
      var p = parse(s.url), r;
      if (!p.key) return;
      if (!has(exact, p.key) || (exact[p.key].kind === 'bericht' && s.kind !== 'bericht')) exact[p.key] = s;
      r = repoOf(p);
      if (r && (!has(repos, r) || repos[r].kind === 'bericht')) {
        repos[r] = s;
        if (s.kind === 'projekt') {
          if (!has(owners, r.split('/')[0])) owners[r.split('/')[0]] = s;
          names.push({name: plain(r.split('/')[1]), source: s});
        }
      }
      if (!has(PLATFORMS, p.host) && !has(OFFICIAL, p.host) && (s.kind === 'bericht' || s.kind === 'tracker')) media[p.host] = s;
    });
    data.blocked.forEach(function (b) {
      blocked[b.repo.toLowerCase()] = b;
      names.push({name: plain(b.repo.split('/')[1]), blocked: b});
    });
    names = names.filter(function (n) { return n.name.length > 4; }).sort(function (a, b) { return b.name.length - a.name.length; });

    function known(s, sub) {
      if (s.kind === 'projekt') return {level: 'ok', title: 'Originalseite des Projekts ' + s.context,
        text: 'Sie ist hier als Quelle verlinkt, zuletzt geprüft am ' + data.checked + '. Das Projekt ist nicht von Rockstar genehmigt, und seine Dateien haben wir nicht getestet.'};
      if (s.kind === 'tracker') return {level: 'known', title: 'Bekannter Tracker: ' + s.label,
        text: 'Wir nutzen diese Seite als Quelle. Sie sammelt Angaben anderer und ist selbst keine Originalquelle.'};
      if (s.kind === 'bericht') return {level: 'known', title: 'Bekannter Bericht: ' + s.label,
        text: 'Er ist hier verlinkt, ist aber keine Originalquelle, sondern berichtet über sie.'};
      return {level: 'ok', title: 'Originalquelle',
        text: (sub ? 'Die Adresse gehört zu einer hier verlinkten Originalquelle: ' : 'Die Adresse ist hier als Original verlinkt: ') + s.label + '.'};
    }
    function notice(b) { return {url: b.url, label: 'Meldung von Take-Two lesen'}; }

    function similar(repo) {
      var name = plain(repo.split('/')[1]);
      for (var i = 0; i < names.length; i++) if (name.indexOf(names[i].name) > -1) return names[i];
      return null;
    }

    // Absichtlich dieselbe Antwort für alles außerhalb der Liste: Eine eigene Antwort (oder keine) bei
    // Leak-Seiten würde verraten, welche Adressen echte Leak-Seiten sind.
    function unlisted() {
      return {level: 'none', title: 'Kein Eintrag',
        text: 'Diese Adresse ist keine der hier verlinkten Quellen. Falls dort GTA 6 für PC, eine EXE oder Spieldateien angeboten werden, lade nichts herunter: Einen offiziellen Download gibt es nicht, solche Dateien sind gestohlen oder Schadsoftware.'};
    }

    return function check(input) {
      var p = parse(input);
      if (p.error) return {level: 'error', title: 'Adresse nicht erkannt', text: p.error};
      if (p.magnet) return {level: 'bad', title: 'Download, keine Quelle',
        text: 'Das ist ein Torrent-Link. Es gibt keinen offiziellen Download von GTA 6 für PC. Öffne ihn nicht.'};
      if (p.disguised) return {level: 'bad', title: 'Getarnte Adresse',
        text: 'Alles vor dem @-Zeichen täuscht nur. Das wirkliche Ziel ist ' + p.real + '. Öffne sie nicht.'};

      var official = Object.keys(OFFICIAL).filter(function (d) { return under(p.real, d); })[0];
      var repo = repoOf(p);

      if (!official && (FILE.test(p.file) || (p.host === 'github.com' && GIT_FILE.test(p.file)) || GIT_HOSTS.indexOf(p.real) > -1)) {
        return {level: 'bad', title: 'Download, keine Quelle',
          text: (repo && has(repos, repo) && repos[repo].kind === 'projekt' ? 'Das Projekt selbst steht in unserer Liste, seine Dateien hat hier aber niemand geprüft. ' : '') +
            'Es gibt keinen offiziellen Download von GTA 6 für PC. Als Beleg reicht die Projektseite oder die Meldung von Take-Two.'};
      }
      if (p.odd) return unlisted(); // fremder Port oder versteckter Schrägstrich: nie als bekannte Quelle werten
      if (repo && has(blocked, repo)) return {level: 'warn', title: 'Gesperrtes Projekt: ' + blocked[repo].target,
        text: 'Das war die Originalseite. Take-Two ließ sie laut Meldung vom ' + blocked[repo].date + ' sperren. Kopien an anderen Orten stammen nicht nachweisbar vom ursprünglichen Team.', link: notice(blocked[repo])};
      if (has(exact, p.key)) return known(exact[p.key], false);
      if (repo && has(repos, repo)) return known(repos[repo], true);
      if (official) return {level: 'ok', title: 'Offizielle Adresse: ' + OFFICIAL[official],
        text: 'Die Seite liegt auf der echten Adresse ' + official + '. Diese einzelne Unterseite ist hier nicht verlinkt.'};

      if (repo) {
        var owner = repo.split('/')[0], twin = similar(repo);
        if (has(owners, owner)) return {level: 'known', title: 'Gleiches Konto wie ' + owners[owner].context,
          text: 'Das Konto ist bekannt, dieses einzelne Projekt steht aber nicht in unserer Liste.', link: {url: owners[owner].url, label: 'Zur bekannten Projektseite'}};
        if (twin) {
          var what = twin.source ? twin.source.context : twin.blocked.target;
          return {level: 'warn', title: 'Nicht das Original von ' + what,
            text: 'Der Name ähnelt ' + what + ', das Konto ist aber ein anderes. Es kann eine Abspaltung, ein fremdes Projekt, eine Kopie oder eine Falle sein.' + (twin.blocked ? ' Das Original ist gesperrt.' : ''),
            link: twin.source ? {url: twin.source.url, label: 'Zum Original'} : notice(twin.blocked)};
        }
      }
      if (under(p.real, 'drunsinn0.github.io')) return {level: 'known', title: 'Das ist dieser Tracker',
        text: 'Wir sammeln Quellen, sind aber selbst keine Originalquelle.'};
      if (has(media, p.host)) return {level: 'known', title: 'Bekannte Seite: ' + media[p.host].label,
        text: 'Andere Inhalte dieser Seite sind hier verlinkt, diese Adresse nicht. Prüfe, worauf sich der Text selbst beruft.'};
      if (/(?:^|\.)xn--/.test(p.real)) return {level: 'warn', title: 'Adresse mit Sonderzeichen',
        text: 'Solche Adressen können bekannte Namen mit fremden Buchstaben nachahmen. Die technische Schreibweise ist ' + p.real + '.'};
      if (SHORT.indexOf(p.host) > -1) return {level: 'warn', title: 'Kurzlink, Ziel unbekannt',
        text: 'Das wirkliche Ziel ist nicht zu sehen. Lass dir die vollständige Adresse geben und prüfe die.'};
      if (!has(PLATFORMS, p.host) && !under(p.real, 'github.io') && !under(p.real, 'github.com') && /r[o0]ckstar|take-?(?:2|two)|g[i1l]thub/.test(p.real)) {
        return {level: 'bad', title: 'Ähnelt einer offiziellen Adresse',
          text: p.real + ' gehört nicht zu den uns bekannten Adressen von Rockstar, Take-Two oder GitHub. Gib dort nichts ein und lade nichts herunter.'};
      }
      return unlisted();
    };
  }

  if (typeof module !== 'undefined' && module.exports) { module.exports = create; return; }

  var form = document.getElementById('checkForm'), field = document.getElementById('checkUrl'), out = document.getElementById('checkOut');
  if (!form || !field || !out) return;
  var check = create(JSON.parse(document.getElementById('checkData').textContent));
  form.hidden = false;
  form.addEventListener('submit', function (ev) {
    ev.preventDefault();
    var r = check(field.value), h = document.createElement('strong'), t = document.createElement('p');
    h.textContent = r.title;
    t.textContent = r.text;
    out.textContent = '';
    out.setAttribute('data-level', r.level);
    out.appendChild(h);
    out.appendChild(t);
    if (r.link) {
      var a = document.createElement('a');
      a.href = r.link.url;
      a.textContent = r.link.label;
      a.target = '_blank';
      a.rel = 'noopener noreferrer nofollow';
      out.appendChild(a);
    }
    field.setAttribute('aria-invalid', String(r.level === 'error'));
  });
  field.addEventListener('input', function () {
    out.textContent = '';
    out.removeAttribute('data-level');
    field.removeAttribute('aria-invalid');
  });
})();
