'use strict';

/* Atelier MBSE — interface locale.
   Toutes les données venant de l'API sont insérées via textContent (helper h). */

const POLL_MS = 750;
const TAILLE_MAX = 20 * 1024 * 1024;
const SEUIL_SCHEMA = 15;
const CAS_EXEMPLE_DEFAUT = 'drone_s2_provisoire';
const ONGLETS = ['entrees', 'proposition', 'livrables'];
const DELAI_TEST_MS = 100000;  // au-delà du plus long délai du test côté moteur (90 s, providers.budget_test)

const state = {
  config: null,
  csrf: null,
  sessions: null,
  sessionId: null,
  session: null,
  analyse: null,
  creation: null,
  preparation: null,
  dernierEnvoi: null,
  envoi: false,
  stopPoll: null,
  agentsUi: { data: null, onglet: null, brouillons: {}, commande: '', resultat: null },
};
let navToken = 0;
const vue = document.getElementById('vue');

/* ---------- Utilitaires DOM ---------- */

const PROPRIETES = new Set(['disabled', 'checked', 'value', 'hidden', 'selected', 'required', 'multiple', 'readOnly']);

function ajouter(el, enfants) {
  for (const e of enfants) {
    if (e == null || e === false || e === '') continue;
    if (Array.isArray(e)) ajouter(el, e);
    else if (e instanceof Node) el.append(e);
    else el.append(document.createTextNode(String(e)));
  }
}

function h(tag, attrs, ...enfants) {
  const el = document.createElement(tag);
  if (attrs) {
    for (const [k, v] of Object.entries(attrs)) {
      if (v == null || v === false) continue;
      if (k === 'class') el.className = v;
      else if (k === 'text') el.textContent = v;
      else if (k.startsWith('on') && typeof v === 'function') el.addEventListener(k.slice(2), v);
      else if (PROPRIETES.has(k)) el[k] = v;
      else el.setAttribute(k, v === true ? '' : String(v));
    }
  }
  ajouter(el, enfants);
  return el;
}

/* replaceChildren tolérant : ignore null/false et aplatit les tableaux. */
function remplacer(el, ...enfants) {
  el.replaceChildren();
  ajouter(el, enfants);
}

const SVG_NS = 'http://www.w3.org/2000/svg';
function s(tag, attrs, ...enfants) {
  const el = document.createElementNS(SVG_NS, tag);
  if (attrs) {
    for (const [k, v] of Object.entries(attrs)) {
      if (v == null || v === false) continue;
      if (k === 'text') el.textContent = v;
      else el.setAttribute(k, String(v));
    }
  }
  for (const e of enfants.flat()) {
    if (e == null || e === false) continue;
    el.append(e instanceof Node ? e : document.createTextNode(String(e)));
  }
  return el;
}

const ICONES = {
  plus: ['M10 4.5v11M4.5 10h11'],
  retour: ['M11.5 4.5 6 10l5.5 5.5'],
  chevron: ['M8 4.5 13.5 10 8 15.5'],
  check: ['M4.5 10.5 8 14l7.5-8'],
  alerte: ['M10 3.2 17.4 16H2.6z', 'M10 8v3.6', 'M10 13.7v.1'],
  info: ['M10 2.8a7.2 7.2 0 1 0 0 14.4a7.2 7.2 0 1 0 0-14.4z', 'M10 9v4.6', 'M10 6.4v.1'],
  telecharger: ['M10 3.5v9', 'M6 8.8l4 4 4-4', 'M4 16h12'],
  fermer: ['M5.5 5.5l9 9M14.5 5.5l-9 9'],
  texte: ['M4 5h12M4 8.5h12M4 12h12M4 15.5h7'],
  document: ['M6 2.8h5.5L15 6.3v10.9H6z', 'M11.3 2.8v3.7H15', 'M8.2 10h4.6M8.2 13h4.6'],
  modele: ['M3 4h5.5v4H3z', 'M11.5 12H17v4h-5.5z', 'M8.5 6h2.5v8h.5'],
  bas: ['M5.5 8 10 12.5 14.5 8'],
  image: ['M3.5 4.5h13v11h-13z', 'M3.5 13l4-4 3.5 3.5 2-2 3.5 3.5', 'M12.6 7.6v.1'],
  apercu: ['M2 10s3-5.5 8-5.5S18 10 18 10s-3 5.5-8 5.5S2 10 2 10z', 'M10 12.4a2.4 2.4 0 1 0 0-4.8 2.4 2.4 0 0 0 0 4.8z'],
  ecran: ['M3 4h14v9.5H3z', 'M7.5 16.5h5', 'M10 13.5v3'],
};

/* ---------- Aides contextuelles (définitions courtes, en français simple) ---------- */

const DEFINITIONS = {
  besoin: ['Besoin', 'Ce que le système doit apporter, dit avec vos mots : sa mission, ses utilisateurs, son environnement.'],
  exigence: ['Exigence', 'Une phrase vérifiable qui dit ce que le système doit faire ou respecter, par exemple « Le drone doit transmettre sa position chaque seconde ».'],
  fonction: ['Fonction', 'Une action que le système ou un acteur réalise, nommée par un verbe : « Mesurer l’altitude », « Afficher l’alerte ».'],
  lien: ['Lien', 'Le rattachement d’une exigence à la fonction qui la réalise. Il permet de retrouver pourquoi chaque fonction existe.'],
  point: ['Point à examiner', 'Une incohérence repérée par les contrôles automatiques. Vous arbitrez les remarques de traçabilité ; les erreurs structurelles doivent être corrigées avant l’export.'],
  capacite: ['Capacité', 'Un service rendu par le système, décrit par un enchaînement de fonctions.'],
  echange: ['Échange', 'Une information ou un flux qui passe d’une fonction à une autre.'],
  capella: ['Capella', 'Logiciel libre de modélisation de systèmes (méthode ARCADIA). L’atelier produit une copie de modèle à ouvrir dedans.'],
  copie: ['Copie', 'L’atelier écrit toujours dans un nouveau modèle : vos fichiers d’origine ne sont jamais modifiés.'],
};

let compteurDefinitions = 0;

/* Bouton « ? » qui déplie une définition courte. Échap ou un clic ailleurs la referme. */
function aideTerme(cle) {
  const def = DEFINITIONS[cle];
  if (!def) return null;
  const id = `definition-${cle}-${compteurDefinitions += 1}`;
  const bulle = h('span', { class: 'definition-bulle', id, role: 'note', hidden: true },
    h('strong', null, def[0]), ' ', def[1]);
  const bouton = h('button', { type: 'button', class: 'definition-bouton', 'aria-expanded': 'false', 'aria-controls': id,
    'aria-label': `Qu’est-ce que : ${def[0].toLowerCase()} ?`, onclick: (e) => { e.stopPropagation(); basculer(bulle.hidden); } }, '?');
  const wrap = h('span', { class: 'definition' }, bouton, bulle);
  function basculer(ouvrir) {
    bulle.hidden = !ouvrir;
    bouton.setAttribute('aria-expanded', String(ouvrir));
    bulle.classList.remove('definition-bulle-gauche');
    if (ouvrir && bulle.getBoundingClientRect().right > document.documentElement.clientWidth - 8) {
      bulle.classList.add('definition-bulle-gauche');
    }
  }
  wrap.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !bulle.hidden) { e.stopPropagation(); basculer(false); bouton.focus(); }
  });
  wrap.addEventListener('focusout', (e) => { if (!wrap.contains(e.relatedTarget)) basculer(false); });
  return wrap;
}

/* Le parcours en trois temps, montré à l'accueil, à la création et pendant la préparation. */
const ETAPES_PARCOURS = [
  ['Décrire', 'Un besoin, des exigences ou un modèle Capella.'],
  ['Relire', 'L’IA propose ; vous approuvez ou demandez une correction.'],
  ['Exporter', 'Modèle Capella et spécification Word, sur une copie.'],
];

function parcours(actif = 0, { libelle = 'Les trois étapes d’une analyse' } = {}) {
  return h('ol', { class: 'parcours', 'aria-label': libelle },
    ETAPES_PARCOURS.map(([titre, desc], i) => {
      const n = i + 1;
      const etat = !actif ? '' : n < actif ? ' parcours-fait' : n === actif ? ' parcours-actif' : '';
      return h('li', { class: `parcours-etape${etat}`, 'aria-current': n === actif ? 'step' : null },
        h('span', { class: 'parcours-num', 'aria-hidden': 'true' }, actif && n < actif ? icone('check') : String(n)),
        h('span', { class: 'parcours-texte' },
          h('span', { class: 'parcours-titre' }, titre, actif && n < actif ? h('span', { class: 'visuellement-cache' }, ' (terminé)') : null),
          h('span', { class: 'parcours-desc' }, desc)));
    }));
}

function icone(nom) {
  return s('svg', { viewBox: '0 0 20 20', width: 18, height: 18, class: 'icone', 'aria-hidden': 'true', focusable: 'false' },
    (ICONES[nom] || []).map((d) => s('path', { d })));
}

function roue() {
  return h('span', { class: 'roue', 'aria-hidden': 'true' });
}

function chargement(message) {
  return h('div', { class: 'chargement', role: 'status' }, roue(), h('span', null, message));
}

/* Libellé de champ, suivi au besoin d'une aide « ? » placée hors du label (nom accessible inchangé). */
function etiquette(pour, libelle, { definition = null, facultatif = false } = {}) {
  return h('div', { class: 'etiquette-ligne' },
    h('label', { class: 'etiquette', for: pour }, libelle, facultatif ? h('span', { class: 'facultatif' }, ' (facultatif)') : null),
    definition ? aideTerme(definition) : null);
}

function blocErreur(message, reessayer, ...extras) {
  return h('div', { class: 'bloc-erreur', role: 'alert' },
    icone('alerte'),
    h('div', { class: 'bloc-erreur-corps' },
      h('p', { class: 'bloc-erreur-titre' }, 'Un problème est survenu'),
      h('p', null, message),
      (reessayer || extras.length) ? h('div', { class: 'actions' },
        reessayer && h('button', { type: 'button', class: 'bouton bouton-secondaire', onclick: reessayer }, 'Réessayer'),
        extras) : null));
}

function lienRetour() {
  return h('a', { class: 'retour', href: '#/' }, icone('retour'), 'Analyses');
}

function occuper(bouton, libelle) {
  if (!bouton) return;
  bouton._contenu = [...bouton.childNodes];
  bouton.disabled = true;
  bouton.setAttribute('aria-busy', 'true');
  bouton.replaceChildren(roue(), h('span', null, libelle));
}

function liberer(bouton) {
  if (!bouton) return;
  bouton.disabled = false;
  bouton.removeAttribute('aria-busy');
  if (bouton._contenu) bouton.replaceChildren(...bouton._contenu);
}

function notifier(message, ton = 'info') {
  const zone = document.getElementById('notifications');
  const el = h('div', { class: `toast toast-${ton}`, role: ton === 'erreur' ? 'alert' : 'status' },
    h('span', null, message),
    h('button', { type: 'button', class: 'toast-fermer', 'aria-label': 'Fermer la notification', onclick: () => el.remove() }, icone('fermer')));
  zone.append(el);
  setTimeout(() => el.remove(), ton === 'erreur' ? 9000 : 5000);
}

function annoncer(message) {
  const zone = document.getElementById('annonce');
  zone.textContent = '';
  setTimeout(() => { zone.textContent = message; }, 40);
}

function focusTitre() {
  const titre = vue.querySelector('h1');
  if (titre) {
    titre.setAttribute('tabindex', '-1');
    titre.focus({ preventScroll: true });
  }
  window.scrollTo(0, 0);
}

function fermerModales() {
  document.querySelectorAll('dialog[open]').forEach((d) => d.close());
}

const mouvementReduit = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

/* ---------- Formatage ---------- */

const enc = encodeURIComponent;
const fmtDate = new Intl.DateTimeFormat('fr-FR', { day: 'numeric', month: 'long', year: 'numeric', hour: '2-digit', minute: '2-digit' });
const fmtRel = new Intl.RelativeTimeFormat('fr', { numeric: 'auto' });

function horodatage(v) {
  if (v == null || v === '') return 0;
  if (typeof v === 'number') return v < 1e12 ? v * 1000 : v;
  const t = Date.parse(v);
  return Number.isNaN(t) ? 0 : t;
}

function dateLisible(v) {
  const t = horodatage(v);
  if (!t) return '';
  const diff = (t - Date.now()) / 1000;
  const a = Math.abs(diff);
  if (a < 60) return 'à l’instant';
  if (a < 3600) return fmtRel.format(Math.round(diff / 60), 'minute');
  if (a < 86400) return fmtRel.format(Math.round(diff / 3600), 'hour');
  if (a < 7 * 86400) return fmtRel.format(Math.round(diff / 86400), 'day');
  return `le ${fmtDate.format(t)}`;
}

function duree(ms) {
  const sec = Math.max(0, Math.round(ms / 1000));
  if (sec < 60) return `${sec} s`;
  return `${Math.floor(sec / 60)} min ${String(sec % 60).padStart(2, '0')} s`;
}

function taille(o) {
  if (typeof o !== 'number' || !Number.isFinite(o)) return '';
  if (o < 1024) return `${o} o`;
  if (o < 1048576) return `${Math.round(o / 1024)} Ko`;
  return `${(o / 1048576).toFixed(1).replace('.', ',')} Mo`;
}

function pluriel(n, singulier, pluriel_) {
  return `${n} ${n > 1 ? pluriel_ : singulier}`;
}

function tronque(t, n) {
  const v = String(t ?? '');
  return v.length > n ? `${v.slice(0, n - 1).trimEnd()}…` : v;
}

function humaniser(cle) {
  const t = String(cle).replace(/[_-]+/g, ' ').trim();
  return t.charAt(0).toUpperCase() + t.slice(1);
}

/* Convertit une valeur inconnue en texte lisible, sans jamais l'interpréter comme HTML. */
function texte(v) {
  if (v == null) return '';
  if (typeof v === 'string') return v;
  if (typeof v === 'number' || typeof v === 'boolean') return String(v);
  if (Array.isArray(v)) return v.map(texte).filter(Boolean).join(', ');
  const direct = v.nom ?? v.label ?? v.titre ?? v.title ?? v.texte ?? v.message ?? v.comment ?? v.commentaire ?? v.name;
  if (direct != null) return texte(direct);
  return Object.entries(v).map(([k, x]) => `${humaniser(k)} : ${texte(x)}`).join(' · ');
}

function nomFichier(v) {
  const t = typeof v === 'string' ? v : (v?.name ?? v?.nom ?? v?.filename ?? '');
  return String(t).split(/[\\/]/).pop();
}

/* ---------- Mémoire locale (jamais de secret) ---------- */

const memoire = {
  lire() {
    try { return JSON.parse(localStorage.getItem('atelier.ui')) || {}; } catch { return {}; }
  },
  ecrire(maj) {
    try {
      const v = this.lire();
      maj(v);
      localStorage.setItem('atelier.ui', JSON.stringify(v));
    } catch { /* stockage indisponible : sans conséquence */ }
  },
};

/* Génération pas à pas (préférence de ce poste) : pause après l'agent SA, avant les exigences. */
function pasAPas() {
  return memoire.lire().pasAPas === true;
}

/* Analyse en pause à l'étape de l'analyse système (génération pas à pas) : l'accord lance l'agent Exigences. */
function etapeSA(sess) {
  return sess?.stage === 'sa';
}

function oublierJob(sid) {
  memoire.ecrire((v) => { if (v.jobs) delete v.jobs[sid]; });
}

/* ---------- API ---------- */

class ErreurApi extends Error {
  constructor(message, status, data) {
    super(message);
    this.status = status;
    this.data = data;
  }
}

const MESSAGES_HTTP = {
  400: 'La demande est incomplète ou invalide.',
  403: 'L’application a refusé la demande. Rechargez la page puis réessayez.',
  404: 'L’élément demandé est introuvable. Il a peut-être été supprimé.',
  409: 'La proposition a changé ou une opération est déjà en cours.',
  413: 'Le fichier dépasse la taille autorisée (20 Mo).',
  415: 'Ce type de fichier n’est pas pris en charge.',
  503: 'Le service est momentanément indisponible.',
};

function messageErreur(data, status) {
  const e = data && (data.error ?? data.message ?? data.detail);
  const msg = typeof e === 'string' ? e : (e && typeof e === 'object' ? (e.message || e.detail) : '');
  if (msg) return String(msg);
  return MESSAGES_HTTP[status] || `Une erreur inattendue est survenue (code ${status}).`;
}

async function requete(methode, chemin, corps, { multipart = false, retente = true, delai = 0 } = {}) {
  const options = { method: methode, headers: { Accept: 'application/json' }, credentials: 'same-origin' };
  if (methode !== 'GET') {
    if (state.csrf) options.headers['X-MBSE-Token'] = state.csrf;
    if (multipart) options.body = corps;
    else {
      options.headers['Content-Type'] = 'application/json';
      options.body = JSON.stringify(corps ?? {});
    }
  }
  // Délai maximal facultatif : la demande est abandonnée côté interface au-delà.
  let minuteur = null;
  if (delai > 0) {
    const ctrl = new AbortController();
    options.signal = ctrl.signal;
    minuteur = setTimeout(() => ctrl.abort(), delai);
  }
  let rep;
  try {
    rep = await fetch(chemin, options);
  } catch (e) {
    clearTimeout(minuteur);
    if (e?.name === 'AbortError') {
      throw new ErreurApi(`Aucune réponse après ${Math.round(delai / 1000)} s. Le service est peut-être lent ou injoignable ; réessayez plus tard.`, 0, { code: 'timeout' });
    }
    throw new ErreurApi('L’application locale ne répond pas. Vérifiez qu’Atelier MBSE est toujours ouvert, puis réessayez.', 0);
  }
  let data = null;
  if ((rep.headers.get('content-type') || '').includes('json')) {
    try { data = await rep.json(); } catch { data = null; }
  } else if (!rep.ok) {
    try {
      const t = (await rep.text()).trim();
      if (t && !t.startsWith('<')) data = { error: t.slice(0, 300) };
    } catch { /* corps illisible */ }
  }
  clearTimeout(minuteur);
  if (!rep.ok) {
    // Jeton expiré (redémarrage du backend) : la demande a été rejetée sans effet, on renouvelle une fois.
    if (rep.status === 403 && methode !== 'GET' && retente) {
      try { await chargerConfig(); } catch { /* l'erreur d'origine sera remontée */ }
      return requete(methode, chemin, corps, { multipart, retente: false, delai });
    }
    throw new ErreurApi(messageErreur(data, rep.status), rep.status, data);
  }
  return data ?? {};
}

const api = {
  config: () => requete('GET', '/api/config'),
  async enregistrerConfig(corps) {
    try {
      return await requete('POST', '/api/config', corps);
    } catch (e) {
      if (e.status === 404 || e.status === 405) return requete('POST', '/api/config/llm', corps);
      throw e;
    }
  },
  testerConfig: (corps) => requete('POST', '/api/config/test', corps, { delai: DELAI_TEST_MS }),
  sessions: () => requete('GET', '/api/sessions'),
  session: (id) => requete('GET', `/api/sessions/${enc(id)}`),
  creer: (corps) => requete('POST', '/api/sessions', corps),
  televerser: (fd) => requete('POST', '/api/uploads', fd, { multipart: true }),
  job: (id) => requete('GET', `/api/jobs/${enc(id)}`),
  decision: (id, corps) => requete('POST', `/api/sessions/${enc(id)}/decision`, corps),
  capella: (id, revision) => requete('POST', `/api/sessions/${enc(id)}/capella`, { revision, open: true }),
  reprendre: (id, revision) => requete('POST', `/api/sessions/${enc(id)}/resume`, { revision }),
  // Aller-retour après l'export : nouvelle analyse qui repart de la version approuvée de celle-ci.
  modifier: (id, corps) => requete('POST', `/api/sessions/${enc(id)}/revise`, corps),
  // Avec une analyse : réglages IA épinglés de cette analyse ; sans : réglages généraux.
  agents: (sessionId) => requete('GET', sessionId ? `/api/agents?session_id=${enc(sessionId)}` : '/api/agents'),
  commande: (corps) => requete('POST', '/api/commands', corps),
  rapportUsage: (corps) => requete('POST', '/api/usage-report', corps),
};

async function chargerConfig() {
  const c = await api.config();
  state.config = c && typeof c === 'object' ? c : {};
  if (state.config.csrf_token) state.csrf = state.config.csrf_token;
  majEntete();
  return state.config;
}

const cfg = () => state.config || {};

/* ---------- Normalisation des données ---------- */

const ETATS_JOB = {
  done: 'done', complete: 'done', completed: 'done', success: 'done', succeeded: 'done', finished: 'done',
  error: 'error', failed: 'error', failure: 'error',
  queued: 'queued', pending: 'queued',
  running: 'running', started: 'running', in_progress: 'running',
};

function normaliserJob(j) {
  const brut = String(j?.state ?? j?.status ?? '').toLowerCase();
  return {
    ...j,
    state: ETATS_JOB[brut] || 'running',
    steps: Array.isArray(j?.steps) ? j.steps : [],
    session_id: j?.session_id ?? j?.session ?? null,
  };
}

function libelleEtape(t) {
  return typeof t === 'string' ? t : texte(t?.label ?? t?.nom ?? t?.name ?? t?.message ?? t);
}

function messageJob(job) {
  const e = job?.error;
  if (typeof e === 'string' && e) return e;
  if (e && typeof e === 'object' && (e.message || e.detail)) return String(e.message || e.detail);
  return 'Le calcul s’est arrêté sans message explicatif.';
}

function listeSessions(d) {
  const arr = Array.isArray(d) ? d : (d?.sessions || d?.items || []);
  return arr
    .filter((x) => x && x.id != null)
    .map((x) => ({ ...x, updated: x.updated ?? x.updated_at ?? null }))
    .sort((a, b) => horodatage(b.updated) - horodatage(a.updated));
}

const STATUTS = {
  revue: { libelle: 'À relire', ton: 'ambre' },
  calcul: { libelle: 'En cours de calcul', ton: 'petrole' },
  termine: { libelle: 'Livrables produits', ton: 'vert' },
  incomplet: { libelle: 'Livrables incomplets', ton: 'ambre' },
  interrompu: { libelle: 'Interrompue', ton: 'neutre' },
  echec: { libelle: 'Échec', ton: 'rouge' },
  refuse: { libelle: 'Refusée', ton: 'neutre' },
  inconnu: { libelle: 'Statut non communiqué', ton: 'neutre' },
};

const ALIAS_STATUT = {
  awaiting_review: 'revue', en_pause: 'revue', pause: 'revue', review: 'revue',
  running: 'calcul', queued: 'calcul', en_cours: 'calcul', pending: 'calcul',
  exported: 'termine', completed: 'termine', complete: 'termine', exporte: 'termine', done: 'termine',
  export_incomplete: 'incomplet', export_incomplet: 'incomplet',
  interrupted: 'interrompu', interrompu: 'interrompu',
  error: 'echec', echec: 'echec', failed: 'echec',
  refuse: 'refuse', refused: 'refuse', rejected: 'refuse',
};

function cleStatut(sess) {
  const brut = String(sess?.status ?? sess?.view?.statut ?? '').toLowerCase();
  return ALIAS_STATUT[brut] || (sess?.view?.en_pause ? 'revue' : 'inconnu');
}

function badgeStatut(sess) {
  const st = STATUTS[cleStatut(sess)];
  return h('span', { class: `badge badge-${st.ton}` }, st.libelle);
}

function titreSession(sess) {
  return sess?.title || sess?.titre || modele(sess)?.titre || 'Analyse sans titre';
}

function revisionDe(sess) {
  return sess?.revision ?? sess?.view?.revision ?? null;
}

function libelleRevision(r) {
  if (r == null || r === '') return '';
  const t = String(r);
  return /^\d+$/.test(t) ? `Révision ${t}` : `Révision ${tronque(t, 10)}`;
}

function modele(sess) {
  if (!sess) return null;
  const etat = sess.view?.etat;
  const candidats = [sess.model, etat?.model, etat?.modele, etat];
  return candidats.find((m) => m && typeof m === 'object' && (Array.isArray(m.fonctions) || Array.isArray(m.exigences))) || null;
}

function anomaliesDe(sess) {
  const a = sess?.anomalies ?? sess?.view?.pause?.anomalies ?? [];
  if (Array.isArray(a)) return a;
  if (a && typeof a === 'object') return Object.values(a).flat();
  return [];
}

function artefacts(sess) {
  return Array.isArray(sess?.artifacts) ? sess.artifacts.filter(Boolean) : [];
}

function idsDe(v) {
  if (v == null) return [];
  return (Array.isArray(v) ? v : [v])
    .map((x) => (x && typeof x === 'object' ? String(x.id ?? '') : String(x)))
    .filter(Boolean);
}

function pousser(map, k, v) {
  const a = map.get(k);
  if (a) { if (!a.includes(v)) a.push(v); } else map.set(k, [v]);
}

function indexer(m) {
  const tous = new Map();
  const fonctions = new Map();
  const exigences = new Map();
  const inscrire = (arr, map) => (Array.isArray(arr) ? arr : []).forEach((o) => {
    if (o && o.id != null) {
      tous.set(String(o.id), o);
      if (map) map.set(String(o.id), o);
    }
  });
  inscrire(m.fonctions, fonctions);
  inscrire(m.exigences, exigences);
  ['capacites', 'echanges', 'chaines', 'contraintes', 'acteurs', 'entites'].forEach((k) => inscrire(m[k]));

  const fctParExigence = new Map();
  const exigencesParFct = new Map();
  (m.liens || []).forEach((l) => {
    const e = String(l?.exigence ?? ''), f = String(l?.fonction ?? '');
    if (!e || !f) return;
    pousser(fctParExigence, e, f);
    pousser(exigencesParFct, f, e);
  });
  const capsParFct = new Map();
  (m.capacites || []).forEach((c) => idsDe(c?.fonctions).forEach((f) => pousser(capsParFct, f, String(c.id))));
  const entrants = new Map(), sortants = new Map();
  (m.echanges || []).forEach((x) => {
    if (!x) return;
    pousser(sortants, String(x.source_fct), x);
    pousser(entrants, String(x.cible_fct), x);
  });
  const nom = (id) => {
    const o = tous.get(String(id));
    if (!o && String(id) === 'Systeme') return 'Système';   // identifiant interne de l'allocation au Système
    return o ? String(o.nom || o.titre || o.label || id) : String(id);
  };
  return { tous, fonctions, exigences, fctParExigence, exigencesParFct, capsParFct, entrants, sortants, nom };
}

/* Anomalies : formats variables, rendus en clair. */
function texteAnomalie(a) {
  if (typeof a === 'string') return a;
  const t = a?.message ?? a?.texte ?? a?.description ?? a?.libelle ?? a?.detail ?? a?.nom;
  return t ? String(t) : 'Point signalé sans description.';
}

const TYPES_ANOMALIE = [
  [/orphelin|isol|sans_lien|unlinked/, 'Élément isolé'],
  [/couvert|couverture|coverage/, 'Couverture'],
  [/cycle|boucle/, 'Boucle'],
  [/doublon|duplic/, 'Doublon'],
  [/alloc/, 'Allocation'],
  [/contrainte/, 'Contrainte'],
  [/echange|flux/, 'Échange'],
  [/nom|libell/, 'Nommage'],
];

function typeAnomalie(a) {
  if (!a || typeof a !== 'object') return null;
  const code = a.type ?? a.code ?? a.categorie ?? a.kind;
  if (!code) return null;
  const c = String(code).toLowerCase();
  const trouve = TYPES_ANOMALIE.find(([re]) => re.test(c));
  return trouve ? trouve[1] : humaniser(code);
}

function elementsAnomalie(a) {
  if (!a || typeof a !== 'object') return [];
  return idsDe(a.elements ?? a.element ?? a.cibles ?? a.cible ?? a.ids ?? a.objet);
}

/* ---------- Fournisseurs ---------- */

function fournisseurs() {
  const p = cfg().providers;
  return Array.isArray(p) ? p.filter((x) => x && x.id != null) : [];
}

function fournisseur(id) {
  return fournisseurs().find((p) => String(p.id) === String(id)) || null;
}

function estExemple(p) {
  return !!p && (p.id === 'faux' || p.demo === true);
}

function fournisseurActuel() {
  return cfg().provider ?? cfg().current_provider ?? cfg().default_provider ?? null;
}

function fournisseurParDefaut() {
  const actuel = fournisseur(fournisseurActuel());
  if (actuel) return actuel.id;
  const memo = fournisseur(memoire.lire().fournisseur);
  return iaUtilisable(memo) ? memo.id : 'faux';
}

function libelleFournisseur(p) {
  if (!p) return 'Fournisseur inconnu';
  if (estExemple(p)) return 'Mode exemple';
  return String(p.label || p.nom || p.id);
}

function detailFournisseur(p) {
  if (estExemple(p)) return 'rejeu d’une analyse enregistrée, sans IA';
  const lieu = p.local ? 'local, sur cet ordinateur' : 'distant';
  const etat = p.configured === false ? (p.local ? 'non disponible' : 'clé à saisir') : (p.local ? 'disponible' : 'clé enregistrée');
  return `${lieu} · ${etat}`;
}

function iaUtilisable(p) {
  return !!p && !estExemple(p) && p.configured !== false && p.available !== false;
}

/* Bandeau d'accueil : visible seulement quand aucune IA réelle n'est prête. */
function bandeauIA() {
  if (!fournisseurs().length) return null;
  const actif = fournisseur(fournisseurActuel());
  const aucune = !fournisseurs().some(iaUtilisable);
  const actifSansCle = actif && !estExemple(actif) && !iaUtilisable(actif);
  if (!aucune && !actifSansCle && !estExemple(actif)) return null;
  return h('aside', { class: 'bandeau-ia', 'aria-labelledby': 'bandeau-ia-titre' },
    icone('info'),
    h('div', { class: 'bandeau-ia-texte' },
      h('p', { id: 'bandeau-ia-titre', class: 'bandeau-ia-titre' }, aucune ? 'Aucune IA n’est encore configurée' : estExemple(actif) ? 'Choisissez une IA pour vos analyses' : `${libelleFournisseur(actif)} n’est pas prêt`),
      h('p', null, 'Choisissez un fournisseur et collez votre clé pour analyser vos propres contenus. L’exemple enregistré reste disponible sans clé.')),
    h('a', { class: 'bouton bouton-secondaire', href: '#/reglages' }, 'Configurer l’IA'));
}

function casExemple() {
  const cas = cfg().demo_cases;
  if (Array.isArray(cas) && cas.length) return cas.filter((c) => c && c.id != null);
  return [{ id: CAS_EXEMPLE_DEFAUT, label: 'Exemple enregistré', description: '' }];
}

/* ---------- Navigation ---------- */

function parseRoute() {
  const brut = location.hash.replace(/^#\/?/, '');
  const parts = brut.split('?')[0].split('/').filter(Boolean).map((p) => {
    try { return decodeURIComponent(p); } catch { return p; }
  });
  if (!parts.length) return { nom: 'accueil' };
  if (parts[0] === 'nouvelle') return { nom: 'nouvelle' };
  if (parts[0] === 'preparation' && parts[1]) return { nom: 'preparation', jobId: parts[1] };
  if (parts[0] === 'analyse' && parts[1]) return { nom: 'analyse', id: parts[1], etape: ONGLETS.includes(parts[2]) ? parts[2] : null };
  if (parts[0] === 'reglages') return { nom: 'reglages' };
  if (parts[0] === 'rapport') return { nom: 'rapport' };
  if (parts[0] === 'agents') {
    // #/agents?analyse=<id> : écran ouvert depuis une analyse.
    let sessionId = null;
    try { sessionId = new URLSearchParams(brut.split('?')[1] || '').get('analyse'); } catch { sessionId = null; }
    return { nom: 'agents', sessionId: sessionId || null };
  }
  return { nom: 'introuvable' };
}

function aller(hash) {
  if (location.hash === hash) render();
  else location.hash = hash;
}

function arreterSuivi() {
  if (state.stopPoll) {
    state.stopPoll();
    state.stopPoll = null;
  }
}

/* Interrogation périodique, liée à la page courante : s'arrête dès que l'on navigue. */
function suivre(fn, { delai = POLL_MS, surErreur } = {}) {
  arreterSuivi();
  const jeton = navToken;
  let actif = true, minuteur = null, echecs = 0;
  const tour = async () => {
    if (!actif || jeton !== navToken) return;
    let continuer = true;
    try {
      continuer = (await fn(() => actif && jeton === navToken)) !== false;
      echecs = 0;
    } catch (e) {
      if (!actif || jeton !== navToken) return;
      echecs += 1;
      continuer = surErreur ? surErreur(e, echecs) !== false : echecs < 5;
    }
    if (continuer && actif && jeton === navToken) minuteur = setTimeout(tour, delai);
  };
  const stop = () => { actif = false; clearTimeout(minuteur); };
  state.stopPoll = stop;
  tour();
}

function majNav(r) {
  const section = ['reglages', 'agents', 'rapport'].includes(r.nom) ? r.nom : 'analyses';
  document.querySelectorAll('[data-nav]').forEach((a) => {
    if (a.dataset.nav === section) a.setAttribute('aria-current', 'page');
    else a.removeAttribute('aria-current');
  });
  // Rapport d'usage et consignes des agents vivent dans le menu « Plus » : le bouton signale la page ouverte.
  document.getElementById('plus-bouton')?.classList.toggle('nav-actif', section === 'rapport' || section === 'agents');
}

/* Menu « Plus » de la navigation : simple bouton dépliant une liste de liens. */
function fermerMenuPlus(rendreFocus) {
  const bouton = document.getElementById('plus-bouton');
  const menu = document.getElementById('plus-menu');
  if (!bouton || !menu || menu.hidden) return;
  menu.hidden = true;
  bouton.setAttribute('aria-expanded', 'false');
  if (rendreFocus) bouton.focus();
}

function installerMenuPlus() {
  const bouton = document.getElementById('plus-bouton');
  const menu = document.getElementById('plus-menu');
  if (!bouton || !menu) return;
  bouton.addEventListener('click', () => {
    const ouvrir = menu.hidden;
    menu.hidden = !ouvrir;
    bouton.setAttribute('aria-expanded', String(ouvrir));
    if (ouvrir) menu.querySelector('a')?.focus();
  });
  const conteneur = bouton.parentElement;
  conteneur.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !menu.hidden) { e.preventDefault(); fermerMenuPlus(true); return; }
    if ((e.key === 'ArrowDown' || e.key === 'ArrowUp') && !menu.hidden) {
      const liens = [...menu.querySelectorAll('a')];
      const i = liens.indexOf(document.activeElement);
      e.preventDefault();
      const j = e.key === 'ArrowDown' ? (i + 1) % liens.length : (i <= 0 ? liens.length - 1 : i - 1);
      liens[j].focus();
    }
  });
  conteneur.addEventListener('focusout', (e) => { if (!conteneur.contains(e.relatedTarget)) fermerMenuPlus(false); });
  menu.addEventListener('click', (e) => { if (e.target.closest('a')) fermerMenuPlus(false); });
  document.addEventListener('click', (e) => { if (!conteneur.contains(e.target)) fermerMenuPlus(false); });
}

function majEntete() {
  const v = document.getElementById('version');
  const version = cfg().version;
  v.textContent = version ? `version ${version}` : '';
}

function titreDocument(t) {
  document.title = t ? `${t} — Atelier MBSE` : 'Atelier MBSE';
}

function render() {
  navToken += 1;
  arreterSuivi();
  fermerModales();
  fermerMenuPlus(false);
  const r = parseRoute();
  majNav(r);
  vue.replaceChildren();
  vue.classList.toggle('vue-large', r.nom === 'analyse');
  switch (r.nom) {
    case 'accueil': vueAccueil(); break;
    case 'nouvelle': vueNouvelle(); break;
    case 'preparation': vuePreparation(r.jobId); break;
    case 'analyse': vueAnalyse(r); break;
    case 'reglages': vueReglages(); break;
    case 'agents': vueAgents(r); break;
    case 'rapport': vueRapport(); break;
    default:
      titreDocument('Page introuvable');
      vue.append(lienRetour(), h('h1', { class: 'titre-page' }, 'Page introuvable'),
        h('p', { class: 'sous-titre' }, 'Cette adresse ne correspond à aucune page de l’atelier.'));
      focusTitre();
  }
}

/* ---------- Démarrage d'un calcul ---------- */

async function lancerExemple(casId, bouton) {
  if (state.envoi) return;
  state.envoi = true;
  occuper(bouton, 'Lancement…');
  const cas = casExemple().find((item) => item.id === casId);
  const corps = { case_id: casId, provider: 'faux', max_corrections: 3, title: cas?.label };
  if (pasAPas()) corps.step_by_step = true;
  try {
    const r = await api.creer(corps);
    state.dernierEnvoi = corps;
    allerPreparation(r);
  } catch (e) {
    notifier(e.message, 'erreur');
    liberer(bouton);
  } finally {
    state.envoi = false;
  }
}

function allerPreparation(r) {
  if (r?.job_id) {
    state.preparation = { jobId: String(r.job_id), sessionId: r.session_id ?? null, debut: Date.now() };
    aller(`#/preparation/${enc(r.job_id)}`);
  } else if (r?.session_id) {
    aller(`#/analyse/${enc(r.session_id)}`);
  } else {
    notifier('L’application n’a pas confirmé le démarrage du calcul. Consultez la liste des analyses.', 'erreur');
  }
}

function boutonExemple(cas, libelle = 'Explorer l’exemple', classe = 'bouton bouton-secondaire') {
  const b = h('button', { type: 'button', class: classe, onclick: () => lancerExemple(cas.id, b) }, libelle);
  return b;
}

/* ---------- Accueil ---------- */

async function vueAccueil() {
  titreDocument('Analyses');
  const jeton = navToken;
  const corps = h('div', { class: 'accueil-corps' }, chargement('Chargement de vos analyses…'));
  ajouter(vue, [
    h('header', { class: 'accueil-tete' },
      h('h1', { class: 'titre-page titre-accueil' }, 'Analyses système'),
      h('p', { class: 'sous-titre' }, 'Décrivez un système, relisez la proposition préparée par l’IA, puis récupérez le modèle Capella et la spécification Word.'),
      h('div', { class: 'actions accueil-actions' },
        h('a', { class: 'bouton bouton-principal bouton-grand', href: '#/nouvelle' }, icone('plus'), 'Nouvelle analyse'),
        boutonExemple(casExemple()[0], 'Explorer l’exemple', 'bouton bouton-secondaire bouton-grand')),
      parcours(0)),
    bandeauIA(),
    corps,
    h('footer', { class: 'accueil-pied' },
      h('p', null, 'Vous testez l’atelier pour l’équipe ? ',
        h('a', { href: '#/rapport' }, 'Préparer le rapport d’usage'),
        ' : des mesures seulement, rien n’est envoyé.'))]);
  focusTitre();

  const charger = async () => {
    const d = await api.sessions();
    if (jeton !== navToken) return false;
    state.sessions = listeSessions(d);
    remplacer(corps, contenuAccueil(state.sessions));
    return state.sessions.some((x) => cleStatut(x) === 'calcul');
  };
  try {
    if (await charger()) suivre(charger, { delai: 4000 });
  } catch (e) {
    if (jeton !== navToken) return;
    corps.replaceChildren(blocErreur(e.message, () => render()));
  }
}

function metaSession(x) {
  const n = Number(x.requirement_count);
  return [
    x.scenario ? texte(x.scenario) : null,
    Number.isFinite(n) && x.requirement_count != null ? pluriel(n, 'exigence', 'exigences') : null,
    x.updated ? `mise à jour ${dateLisible(x.updated)}` : null,
  ].filter(Boolean).join(' · ');
}

function contenuAccueil(sessions) {
  if (!sessions.length) return etatVide();
  const enRevue = sessions.find((x) => cleStatut(x) === 'revue');
  const lignes = sessions.map((x) => h('li', null,
    h('a', { class: 'analyse-ligne', href: `#/analyse/${enc(x.id)}` },
      h('span', { class: 'analyse-ligne-principal' },
        h('span', { class: 'analyse-ligne-titre' }, titreSession(x)),
        h('span', { class: 'analyse-ligne-meta' }, metaSession(x))),
      badgeStatut(x),
      icone('chevron'))));
  return [
    enRevue && h('section', { class: 'en-avant', 'aria-labelledby': 'en-avant-titre' },
      h('div', { class: 'en-avant-texte' },
        h('p', { class: 'surtitre surtitre-ambre' }, 'Attend votre relecture'),
        h('h2', { id: 'en-avant-titre', class: 'en-avant-titre' }, titreSession(enRevue)),
        h('p', { class: 'en-avant-meta' }, metaSession(enRevue))),
      h('a', { class: 'bouton bouton-secondaire', href: `#/analyse/${enc(enRevue.id)}/proposition` }, 'Reprendre la relecture', icone('chevron'))),
    h('section', { class: 'liste-analyses', 'aria-labelledby': 'liste-titre' },
      h('div', { class: 'section-tete' },
        h('h2', { id: 'liste-titre', class: 'titre-section' }, 'Historique'),
        h('span', { class: 'compte' }, pluriel(sessions.length, 'analyse', 'analyses'))),
      h('ul', { class: 'analyses', role: 'list' }, lignes)),
  ];
}

function etatVide() {
  const cas = casExemple()[0];
  return h('section', { class: 'vide', 'aria-labelledby': 'vide-titre' },
    h('img', { class: 'vide-illustration', src: 'assets/illustration.svg', alt: '', width: 200, height: 142 }),
    h('div', { class: 'vide-texte-bloc' },
      h('h2', { id: 'vide-titre', class: 'vide-titre' }, 'Aucune analyse pour l’instant'),
      h('p', { class: 'vide-texte' }, 'Votre historique apparaîtra ici. Pour voir le résultat avant de configurer une IA, l’exemple enregistré rejoue une analyse complète, de la proposition aux fichiers, sans clé.'),
      cas.description ? h('p', { class: 'aide' }, String(cas.description)) : null));
}

/* ---------- Nouvelle analyse ---------- */

const SOURCES = [
  ['description', 'Un besoin', 'Quelques phrases sur le système à étudier. L’IA en déduit fonctions et exigences.', 'texte'],
  ['document', 'Des exigences', 'Un document PDF, Word ou texte. Chaque exigence est reprise mot pour mot.', 'document'],
  ['capella', 'Un modèle Capella', 'Une analyse système existante à compléter. Le projet d’origine reste intact.', 'modele'],
];

function nouvelleCreation() {
  return { source: 'description', texte: '', titre: '', upload: null, televersement: false, erreurUpload: null, jetonUpload: 0, fournisseur: fournisseurParDefaut() };
}

function etatEnvoi(c) {
  const f = fournisseur(c.fournisseur);
  if (!fournisseurs().length) return { ok: false, ia: true, raison: 'Aucun fournisseur d’IA n’est déclaré par l’application. Vérifiez les réglages.' };
  if (!f) return { ok: false, ia: true, raison: 'Choisissez l’IA qui prépare la proposition.' };
  if (estExemple(f)) return { ok: false, ia: true, raison: 'Le mode exemple rejoue une analyse enregistrée : il ne peut pas traiter votre contenu. Choisissez une IA réelle.' };
  if (f.configured === false) return { ok: false, ia: true, raison: `${libelleFournisseur(f)} n’est pas prêt : configurez-le dans Réglages.` };
  if (c.televersement) return { ok: false, raison: 'Lecture du fichier en cours…' };
  if (c.source === 'description' && c.texte.trim().length < 20) return { ok: false, raison: 'Décrivez le système en quelques phrases (20 caractères au moins) pour continuer.' };
  if (c.source === 'document' && !c.upload) return { ok: false, raison: 'Ajoutez le document d’exigences pour continuer.' };
  if (c.source === 'capella' && !c.upload) return { ok: false, raison: 'Ajoutez les fichiers du modèle Capella pour continuer.' };
  return { ok: true };
}

function vueNouvelle() {
  titreDocument('Nouvelle analyse');
  const c = state.creation ??= nouvelleCreation();
  if (!fournisseur(c.fournisseur) && fournisseurs().length) c.fournisseur = fournisseurParDefaut();

  const champs = h('div', { class: 'champs-source' });
  const apercu = h('div', { class: 'apercu-zone', 'aria-live': 'polite' });
  const noteF = h('div', { class: 'note-fournisseur' });
  const aide = h('p', { class: 'aide-envoi', id: 'aide-envoi' });
  const lienIA = h('a', { class: 'lien-fleche', href: '#/reglages', hidden: true }, 'Configurer l’IA dans Réglages');
  const erreur = h('p', { class: 'erreur-formulaire', role: 'alert', hidden: true });
  const bouton = h('button', { type: 'submit', class: 'bouton bouton-principal bouton-grand', 'aria-describedby': 'aide-envoi' }, 'Préparer la proposition');
  const resumeIA = h('span', { class: 'repli-resume' });
  const repliIA = h('details', { class: 'repli' });

  const majEnvoi = () => {
    const v = etatEnvoi(c);
    bouton.disabled = !v.ok || state.envoi;
    aide.replaceChildren(v.ok ? 'Vous relirez la proposition avant la création des livrables.'
      : estExemple(fournisseur(c.fournisseur)) ? 'Configurez une IA pour préparer votre propre contenu.' : v.raison);
    aide.classList.toggle('aide-envoi-bloque', !v.ok);
    lienIA.hidden = v.ok || !v.ia;
  };

  const champTexte = (id, libelle, aideTexte, lignes, placeholder, { definition = null, facultatif = false } = {}) => [
    etiquette(id, libelle, { definition, facultatif }),
    h('textarea', { id, class: 'champ champ-texte', rows: lignes, value: c.texte, placeholder, 'aria-describedby': `${id}-aide`, oninput: (e) => { c.texte = e.target.value; majEnvoi(); } }),
    h('p', { class: 'aide', id: `${id}-aide` }, aideTexte),
  ];

  const majApercu = () => {
    apercu.replaceChildren();
    if (c.televersement) apercu.append(chargement('Lecture du contenu…'));
    else if (c.erreurUpload) apercu.append(h('p', { class: 'erreur-formulaire', role: 'alert' }, c.erreurUpload));
    else if (c.upload) {
      const u = c.upload;
      const n = Number(u.requirements_count);
      const noms = Array.isArray(u.names) ? u.names.map(nomFichier).join(', ') : '';
      const meta = [noms, u.scenario ? `scénario : ${texte(u.scenario)}` : null,
        u.requirements_count != null && Number.isFinite(n) ? pluriel(n, 'exigence détectée', 'exigences détectées') : null].filter(Boolean).join(' · ');
      apercu.append(h('div', { class: 'apercu' },
        h('div', { class: 'apercu-tete' },
          h('div', null,
            h('p', { class: 'apercu-titre' }, icone('check'), 'Contenu reconnu'),
            meta && h('p', { class: 'apercu-meta' }, meta)),
          h('button', { type: 'button', class: 'bouton bouton-discret', onclick: retirer }, 'Retirer')),
        u.text
          ? h('pre', { class: 'apercu-texte', tabindex: '0', 'aria-label': 'Texte reconnu' }, tronque(u.text, 8000))
          : h('p', { class: 'muet' }, c.source === 'capella'
            ? 'Aucun texte n’a été extrait : le modèle sera lu tel quel.'
            : 'Aucun texte n’a pu être extrait. S’il s’agit d’un document scanné, fournissez une version texte.')));
    }
  };

  const retirer = () => {
    c.upload = null;
    c.erreurUpload = null;
    const input = champs.querySelector('input[type="file"]');
    if (input) input.value = '';
    majApercu();
    majEnvoi();
    input?.focus();
  };

  const deposer = (fichiers, precision) => {
    const fd = new FormData();
    fichiers.forEach((f) => fd.append('files', f, f.name));
    if (precision) fd.append('text', precision);
    return api.televerser(fd);
  };

  const televerser = async (input) => {
    const fichiers = [...(input.files || [])];
    if (!fichiers.length) return;
    const exts = c.source === 'document' ? ['pdf', 'docx', 'txt'] : ['zip', 'aird', 'capella', 'afm'];
    const ext = (f) => f.name.split('.').pop().toLowerCase();
    const refuser = (msg) => { c.erreurUpload = msg; c.upload = null; input.value = ''; majApercu(); majEnvoi(); };
    const mauvais = fichiers.find((f) => !exts.includes(ext(f)));
    if (mauvais) return refuser(`« ${mauvais.name} » n’est pas pris en charge. Formats acceptés : ${exts.map((e) => `.${e}`).join(', ')}.`);
    const total = fichiers.reduce((n, f) => n + f.size, 0);
    if (total > TAILLE_MAX) return refuser(`Les fichiers pèsent ${taille(total)} ; la limite est de 20 Mo.`);
    if (c.source === 'capella' && fichiers.length > 1 && fichiers.some((f) => ext(f) === 'zip')) {
      return refuser('Choisissez soit une archive .zip, soit les fichiers .aird, .capella et .afm, mais pas les deux.');
    }
    const jeton = ++c.jetonUpload;
    c.televersement = true;
    c.erreurUpload = null;
    c.upload = null;
    majApercu();
    majEnvoi();
    const precision = c.source === 'document' ? c.texte.trim() : '';
    try {
      const r = await deposer(fichiers, precision);
      if (jeton !== c.jetonUpload) return;
      c.upload = r;
      c.fichiers = fichiers;
      c.precisionJointe = precision;
      annoncer('Contenu lu. Vérifiez le texte reconnu avant de continuer.');
    } catch (e) {
      if (jeton !== c.jetonUpload) return;
      c.erreurUpload = e.message;
      input.value = '';
    }
    c.televersement = false;
    majApercu();
    majEnvoi();
  };

  const majChamps = () => {
    const titre = [
      etiquette('titre', 'Titre de l’analyse', { facultatif: true }),
      h('input', { id: 'titre', class: 'champ', type: 'text', value: c.titre, maxlength: '120', autocomplete: 'off', 'aria-describedby': 'titre-aide', oninput: (e) => { c.titre = e.target.value; } }),
      h('p', { class: 'aide', id: 'titre-aide' }, 'Pour retrouver l’analyse dans l’historique. Sinon, l’IA propose un titre court.'),
    ];
    if (c.source === 'description') {
      champs.replaceChildren(...champTexte('description', 'Décrivez le besoin',
        'Exemple : « Un drone d’inspection de lignes électriques, piloté depuis une station au sol, doit repérer les défauts et transmettre des photos géolocalisées. »',
        8, 'Mission, utilisateurs, environnement, contraintes connues…', { definition: 'besoin' }), ...titre);
      return;
    }
    const doc = c.source === 'document';
    champs.replaceChildren(
      etiquette('fichiers', doc ? 'Document d’exigences' : 'Fichiers du projet Capella', { definition: doc ? 'exigence' : 'capella' }),
      h('div', { class: 'depot' },
        h('span', { class: 'depot-icone', 'aria-hidden': 'true' }, icone(doc ? 'document' : 'modele')),
        h('input', { id: 'fichiers', class: 'champ-fichier', type: 'file', accept: doc ? '.pdf,.docx,.txt' : '.zip,.aird,.capella,.afm', multiple: !doc, 'aria-describedby': 'fichiers-aide', onchange: (e) => televerser(e.target) })),
      h('p', { class: 'aide', id: 'fichiers-aide' }, doc
        ? 'PDF, Word (.docx) ou texte (.txt), 20 Mo au maximum. Exemple de ligne reconnue : « Le système doit enregistrer chaque vol. »'
        : 'Une archive .zip du projet, ou les fichiers .aird, .capella et .afm sélectionnés ensemble, 20 Mo au total.'),
      apercu,
      ...champTexte('precisions', doc ? 'Précisions pour l’analyse' : 'Ce que l’analyse doit compléter',
        doc ? 'Exemple : « Insister sur la sécurité des opérateurs au sol. » Ce texte accompagne le document sans le remplacer.'
          : 'Exemple : « Ajouter les fonctions de maintenance. » Ce texte accompagne le modèle sans le remplacer.', 3, '', { facultatif: true }),
      ...titre);
    majApercu();
  };

  const majFournisseur = () => {
    const f = fournisseur(c.fournisseur);
    noteF.replaceChildren();
    noteF.hidden = !f || estExemple(f);
    resumeIA.replaceChildren(
      h('span', { class: 'repli-titre' }, 'IA utilisée'),
      h('span', { class: 'repli-valeur' }, f ? libelleFournisseur(f) : 'aucune'),
      f && h('span', { class: `badge badge-${iaUtilisable(f) ? 'vert' : 'ambre'}` }, iaUtilisable(f) ? (f.local ? 'Sur cet ordinateur' : 'Prête') : (estExemple(f) ? 'Sans IA' : 'À configurer')));
    if (!f) return;
    if (estExemple(f)) return;
    if (f.configured === false) {
      noteF.className = 'note-fournisseur note-ambre';
      noteF.append(icone('info'), h('div', null,
        h('p', null, f.local ? `${libelleFournisseur(f)} n’est pas disponible sur cet ordinateur pour le moment.` : `${libelleFournisseur(f)} a besoin d’une clé d’API.`),
        h('a', { class: 'bouton bouton-discret', href: '#/reglages' }, 'Ouvrir les réglages')));
    } else {
      noteF.className = 'note-fournisseur';
      noteF.append(icone('info'), h('p', null, f.local
        ? 'Traitement local : votre contenu reste sur cet ordinateur.'
        : `IA distante : la consigne et le contenu fourni sont envoyés à ${libelleFournisseur(f)} pour préparer la proposition.`));
    }
  };

  const soumettre = async (e) => {
    e.preventDefault();
    if (state.envoi) return;
    const v = etatEnvoi(c);
    if (!v.ok) { annoncer(v.raison); return; }
    const corps = { provider: c.fournisseur, max_corrections: 3 };
    if (pasAPas()) corps.step_by_step = true;
    if (c.source !== 'document') corps.text = c.texte.trim();
    if (c.source !== 'description' && c.upload?.upload_id) corps.upload_id = c.upload.upload_id;
    if (c.titre.trim()) corps.title = c.titre.trim();
    state.envoi = true;
    erreur.hidden = true;
    occuper(bouton, 'Préparation…');
    try {
      if (c.source === 'document' && c.texte.trim() !== c.precisionJointe) {
        const precision = c.texte.trim();
        c.upload = await deposer(c.fichiers, precision);
        c.precisionJointe = precision;
        corps.upload_id = c.upload.upload_id;
      }
      const r = await api.creer(corps);
      memoire.ecrire((m) => { m.fournisseur = c.fournisseur; });
      state.dernierEnvoi = corps;
      allerPreparation(r);
    } catch (err) {
      erreur.textContent = err.message;
      erreur.hidden = false;
      liberer(bouton);
      majEnvoi();
    } finally {
      state.envoi = false;
    }
  };

  const choix = SOURCES.map(([val, titre, desc, ic]) => h('label', { class: 'choix' },
    h('input', { type: 'radio', name: 'source', value: val, checked: c.source === val, onchange: () => {
      c.source = val;
      c.upload = null;
      c.erreurUpload = null;
      c.televersement = false;
      c.jetonUpload += 1;
      majChamps();
      majEnvoi();
    } }),
    h('span', { class: 'choix-icone', 'aria-hidden': 'true' }, icone(ic)),
    h('span', { class: 'choix-texte' }, h('span', { class: 'choix-titre' }, titre), h('span', { class: 'choix-desc' }, desc))));

  const options = fournisseurs().map((p) => h('option', { value: p.id }, `${libelleFournisseur(p)} — ${detailFournisseur(p)}`));
  const selectF = options.length
    ? h('select', { id: 'fournisseur', class: 'champ', 'aria-describedby': 'fournisseur-aide', onchange: (e) => { c.fournisseur = e.target.value; majFournisseur(); majEnvoi(); } }, options)
    : null;
  if (selectF) selectF.value = String(c.fournisseur);

  // L'IA reste repliée quand elle est prête ; dépliée d'emblée si elle bloque l'envoi.
  repliIA.open = !iaUtilisable(fournisseur(c.fournisseur));
  ajouter(repliIA, [
    h('summary', null, resumeIA, h('span', { class: 'repli-action' }, 'Modifier')),
    h('div', { class: 'repli-corps' },
      selectF
        ? [etiquette('fournisseur', 'Qui prépare la proposition ?'), selectF,
          h('p', { class: 'aide', id: 'fournisseur-aide' }, 'Pour ajouter une clé ou changer le modèle par défaut, passez par Réglages.')]
        : h('p', { class: 'muet' }, 'Aucun fournisseur n’est déclaré par l’application.'),
      noteF)]);

  vue.append(
    lienRetour(),
    h('header', { class: 'page-tete page-tete-simple' },
      h('div', { class: 'page-tete-texte' },
        h('h1', { class: 'titre-page' }, 'Nouvelle analyse'),
        h('p', { class: 'sous-titre' }, 'Indiquez d’où vous partez. L’IA prépare une proposition ; vous la relirez avant la création des livrables.')),
      parcours(1, { libelle: 'Étape actuelle du parcours' })),
    h('form', { class: 'creation', novalidate: true, onsubmit: soumettre },
      h('fieldset', { class: 'bloc-form' },
        h('legend', { class: 'legende' }, 'De quoi partez-vous ?'),
        h('div', { class: 'choix-grille' }, choix)),
      h('section', { class: 'bloc-form', 'aria-labelledby': 'titre-contenu' },
        h('h2', { class: 'legende', id: 'titre-contenu' }, 'Votre contenu'),
        champs),
      repliIA,
      h('label', { class: 'case case-pas-a-pas', for: 'pas-a-pas' },
        h('input', { type: 'checkbox', id: 'pas-a-pas', checked: pasAPas(), onchange: (e) => memoire.ecrire((v) => { v.pasAPas = e.target.checked; }) }),
        h('span', null, h('strong', null, 'Génération pas à pas'),
          h('span', { class: 'aide case-aide' }, 'L’IA s’arrête après l’analyse système (fonctions, échanges, capacités, chaînes) : vous la validez ou la faites corriger avant qu’elle ne rédige les exigences. Vaut aussi pour les exemples.'))),
      h('div', { class: 'envoi' }, h('div', { class: 'envoi-texte' }, aide, lienIA, erreur), bouton)),
    h('aside', { class: 'encart-exemple', 'aria-labelledby': 'encart-titre' },
      h('div', { class: 'encart-tete' },
        h('h2', { id: 'encart-titre', class: 'titre-section' }, 'Pas encore de clé ?'),
        h('p', { class: 'muet' }, 'Chaque exemple rejoue une analyse enregistrée de bout en bout, sans IA ni clé. Il ne lit pas votre contenu.')),
      h('ul', { class: 'cas-liste', role: 'list' }, casExemple().map((cas) => h('li', { class: 'cas' },
        h('div', null, h('p', { class: 'cas-titre' }, String(cas.label || 'Exemple enregistré')), cas.description && h('p', { class: 'cas-desc' }, String(cas.description))),
        boutonExemple(cas, 'Explorer'))))));

  majChamps();
  majFournisseur();
  majEnvoi();
  focusTitre();
}

/* ---------- Progression d'un calcul ---------- */

function panneauProgression(job, debut, titre) {
  const enErreur = job.state === 'error';
  const depart = horodatage(job.started_at ?? job.created_at ?? job.started ?? job.created);
  const ecoule = depart ? `Temps écoulé : ${duree(Date.now() - depart)}` : (debut ? `Suivi depuis ${duree(Date.now() - debut)}` : '');
  return h('section', { class: `progression${enErreur ? ' progression-erreur' : ''}`, 'aria-label': titre },
    h('div', { class: 'progression-tete' },
      h('h2', { class: 'progression-titre' }, enErreur ? 'Le calcul n’a pas abouti' : titre),
      !enErreur && ecoule && h('p', { class: 'progression-duree' }, ecoule)),
    h('ol', { class: 'etapes-calcul' },
      job.steps.map((t) => h('li', { class: 'etape-faite' }, icone('check'), h('span', null, libelleEtape(t)))),
      !enErreur && h('li', { class: 'etape-active', 'aria-current': 'step' }, roue(),
        h('span', null, job.state === 'queued' ? 'En attente de démarrage' : (job.steps.length ? 'Étape suivante en cours' : 'Démarrage du calcul')))),
    enErreur && h('p', { class: 'progression-message' }, messageJob(job)));
}

function vuePreparation(jobId) {
  titreDocument('Préparation');
  if (state.preparation?.jobId !== jobId) state.preparation = { jobId, sessionId: null, debut: Date.now() };
  const prep = state.preparation;
  const zone = h('div', { class: 'zone-progression' });
  const actions = h('div', { class: 'actions' });
  vue.append(
    lienRetour(),
    h('header', { class: 'page-tete page-tete-simple' },
      h('div', { class: 'page-tete-texte' },
        h('h1', { class: 'titre-page' }, 'Préparation de la proposition'),
        h('p', { class: 'sous-titre' }, 'L’IA construit les fonctions, relie les exigences, puis les contrôles vérifient la cohérence. Vous pouvez quitter cette page : l’analyse restera dans l’historique.')),
      parcours(2, { libelle: 'Étape actuelle du parcours' })),
    zone, actions);
  focusTitre();
  zone.replaceChildren(panneauProgression({ state: 'queued', steps: [] }, prep.debut, 'Préparation en cours'));

  const finErreur = (job) => {
    actions.replaceChildren();
    if (state.dernierEnvoi) {
      const b = h('button', { type: 'button', class: 'bouton bouton-principal', onclick: async () => {
        if (state.envoi) return;
        state.envoi = true;
        occuper(b, 'Nouvel essai…');
        try { allerPreparation(await api.creer(state.dernierEnvoi)); } catch (e) { notifier(e.message, 'erreur'); liberer(b); } finally { state.envoi = false; }
      } }, 'Réessayer');
      actions.append(b);
    }
    const sid = job?.session_id || prep.sessionId;
    if (sid) actions.append(h('a', { class: 'bouton bouton-secondaire', href: `#/analyse/${enc(sid)}` }, 'Ouvrir l’analyse'));
    if (state.creation) actions.append(h('a', { class: 'bouton bouton-discret', href: '#/nouvelle' }, 'Modifier la demande'));
  };

  let nb = 0;
  suivre(async (actif) => {
    const job = normaliserJob(await api.job(jobId));
    if (!actif()) return false;
    if (job.session_id) prep.sessionId = job.session_id;
    if (job.state === 'done') {
      const sid = prep.sessionId;
      state.creation = null;
      // pas à pas : le calcul s'arrête sur les contrôles de l'analyse système, avant l'agent Exigences
      const sa = /analyse système/.test(libelleEtape(job.steps[job.steps.length - 1] || ''));
      notifier(sa ? 'L’analyse système est prête à être relue (étape 1 sur 2).' : 'La proposition est prête à être relue.', 'succes');
      location.replace(sid ? `#/analyse/${enc(sid)}/proposition` : '#/');
      return false;
    }
    if (job.steps.length > nb) {
      nb = job.steps.length;
      annoncer(`Étape terminée : ${libelleEtape(job.steps[nb - 1])}`);
    }
    zone.replaceChildren(panneauProgression(job, prep.debut, 'Préparation en cours'));
    if (job.state === 'error') {
      annoncer('Le calcul n’a pas abouti.');
      finErreur(job);
      return false;
    }
    return true;
  }, {
    surErreur: (e, n) => {
      if (e.status === 404) {
        zone.replaceChildren(blocErreur('Ce calcul n’est plus suivi par l’application, qui a peut-être redémarré. Si l’analyse a été créée, elle figure dans l’historique.', null,
          h('a', { class: 'bouton bouton-secondaire', href: '#/' }, 'Voir l’historique')));
        return false;
      }
      if (n >= 5) {
        zone.replaceChildren(blocErreur(e.message, () => render()));
        return false;
      }
      return true;
    },
  });
}

/* ---------- Analyse ---------- */

async function vueAnalyse(r) {
  const id = r.id;
  const memo = memoire.lire();
  if (state.sessionId !== id || !state.analyse) {
    state.sessionId = id;
    state.session = null;
    state.analyse = { onglet: r.etape || memo.etapes?.[id] || null, selection: memo.selections?.[id] ?? null, job: null, debut: 0, erreurJob: null, idx: null };
  } else if (r.etape) {
    state.analyse.onglet = r.etape;
  }
  titreDocument('Analyse');
  vue.append(lienRetour(), chargement('Ouverture de l’analyse…'));
  const jeton = navToken;
  try {
    const sess = await api.session(id);
    if (jeton !== navToken) return;
    state.session = sess;
  } catch (e) {
    if (jeton !== navToken) return;
    vue.replaceChildren(lienRetour(), h('h1', { class: 'titre-page' }, 'Analyse indisponible'),
      blocErreur(e.status === 404 ? 'Cette analyse est introuvable. Elle a peut-être été supprimée.' : e.message, e.status === 404 ? null : () => render()));
    focusTitre();
    return;
  }
  renderAnalyse();
  demarrerSuiviAnalyse();
  focusTitre();
}

function demarrerSuiviAnalyse() {
  const jobId = memoire.lire().jobs?.[state.sessionId];
  if (jobId) suivreJobSession(jobId.id ?? jobId, jobId.motif ?? null, false);
  else if (cleStatut(state.session) === 'calcul') suivreSessionEnCalcul();
}

async function rechargerAnalyse() {
  const jeton = navToken;
  try {
    const sess = await api.session(state.sessionId);
    if (jeton !== navToken) return;
    state.session = sess;
    renderAnalyse();
    demarrerSuiviAnalyse();
  } catch (e) {
    if (jeton === navToken) notifier(e.message, 'erreur');
  }
}

function gererErreurMutation(e) {
  if (e.status === 409) {
    notifier('La proposition a changé ou une opération est déjà en cours. La version actuelle vient d’être rechargée ; vérifiez-la avant de décider.', 'ambre');
    rechargerAnalyse();
  } else {
    notifier(e.message, 'erreur');
  }
}

function suivreSessionEnCalcul() {
  state.analyse.debut ||= Date.now();
  suivre(async (actif) => {
    const sess = await api.session(state.sessionId);
    if (!actif()) return false;
    state.session = sess;
    if (cleStatut(sess) !== 'calcul') {
      renderAnalyse();
      return false;
    }
    majProgressionAnalyse();
    return true;
  }, { delai: 1500 });
}

const TITRES_MOTIF = {
  capella: 'Vérification et ouverture de la copie dans Capella',
  accord: 'Création de la copie et des livrables',
  'accord-sa': 'Rédaction des exigences sur l’analyse système validée',
  refus: 'Prise en compte de votre demande de correction',
  reprise: 'Reprise de l’analyse',
};

function suivreJobSession(jobId, motif, nouveau = true) {
  const sid = state.sessionId;
  memoire.ecrire((v) => { (v.jobs ??= {})[sid] = { id: jobId, motif }; });
  state.analyse.job = { id: jobId, state: 'queued', steps: [], motif };
  state.analyse.erreurJob = null;
  if (nouveau || !state.analyse.debut) state.analyse.debut = Date.now();
  renderAnalyse();
  let nb = 0;
  suivre(async (actif) => {
    const job = { ...normaliserJob(await api.job(jobId)), motif };
    if (!actif()) return false;
    state.analyse.job = job;
    if (job.steps.length > nb) {
      nb = job.steps.length;
      annoncer(`Étape terminée : ${libelleEtape(job.steps[nb - 1])}`);
    }
    if (job.state !== 'done' && job.state !== 'error') {
      majProgressionAnalyse();
      return true;
    }
    const sess = await api.session(sid);
    if (!actif()) return false;
    oublierJob(sid);
    state.session = sess;
    state.analyse.job = null;
    const k = cleStatut(sess);
    if (job.state === 'error') {
      state.analyse.erreurJob = job;
      annoncer('Le calcul n’a pas abouti.');
    } else if (motif === 'capella') {
      state.analyse.onglet = 'livrables';
      const resultat = resultatCapella(sess.capella);
      notifier(resultat.libelle, resultat.ton === 'vert' ? 'succes' : 'ambre');
    } else if (motif === 'accord-sa' && k === 'revue') {
      state.analyse.onglet = 'proposition';
      notifier('Analyse système validée : la proposition complète, exigences comprises, est prête à être relue.', 'succes');
    } else if (motif === 'accord' || k === 'termine' || k === 'incomplet') {
      state.analyse.onglet = 'livrables';
      notifier(artefacts(sess).length ? 'Les livrables sont disponibles.' : 'Le calcul est terminé.', 'succes');
    } else if (motif === 'refus' && k === 'revue') {
      state.analyse.onglet = 'proposition';
      notifier(etapeSA(sess) ? 'Une nouvelle analyse système est prête à être relue.' : 'Une nouvelle révision de la proposition est prête à être relue.', 'succes');
    }
    renderAnalyse();
    if (k === 'calcul') suivreSessionEnCalcul();
    return false;
  }, {
    surErreur: (e, n) => {
      if (e.status === 404) {
        oublierJob(sid);
        state.analyse.job = null;
        rechargerAnalyse();
        return false;
      }
      if (n >= 5) {
        state.analyse.job = null;
        notifier(`Le suivi du calcul a été interrompu : ${e.message}`, 'erreur');
        renderAnalyse();
        return false;
      }
      return true;
    },
  });
}

function operationEnCours() {
  return !!state.analyse?.job || cleStatut(state.session) === 'calcul';
}

function majProgressionAnalyse() {
  const zone = document.getElementById('progression');
  if (!zone) return;
  const sess = state.session;
  const job = state.analyse.job || (cleStatut(sess) === 'calcul' ? { state: 'running', steps: Array.isArray(sess.steps) ? sess.steps : [] } : null);
  zone.hidden = !job;
  remplacer(zone, job && panneauProgression(job, state.analyse.debut, TITRES_MOTIF[job.motif] || 'Calcul en cours'));
}

function ongletParDefaut(sess, m) {
  const k = cleStatut(sess);
  if ((k === 'termine' || k === 'incomplet') && artefacts(sess).length) return 'livrables';
  return m ? 'proposition' : 'entrees';
}

function renderAnalyse() {
  const sess = state.session;
  const a = state.analyse;
  const m = modele(sess);
  if (!ONGLETS.includes(a.onglet)) a.onglet = ongletParDefaut(sess, m);
  a.idx = m ? indexer(m) : null;
  const titre = titreSession(sess);
  titreDocument(titre);
  const fournisseurSess = fournisseur(sess.provider);
  const meta = [
    m?.scenario || sess.scenario ? texte(m?.scenario || sess.scenario) : null,
    sess.provider ? (fournisseurSess ? libelleFournisseur(fournisseurSess) : String(sess.provider)) : null,
    libelleRevision(revisionDe(sess)),
    (sess.updated || sess.updated_at) ? `mise à jour ${dateLisible(sess.updated || sess.updated_at)}` : null,
  ].filter(Boolean).join(' · ');

  remplacer(vue,
    lienRetour(),
    h('header', { class: 'analyse-tete' },
      h('div', { class: 'analyse-tete-texte' },
        h('div', { class: 'analyse-tete-ligne' }, h('h1', { class: 'titre-page' }, titre), badgeStatut(sess)),
        meta && h('p', { class: 'analyse-meta' }, meta)),
      h('div', { class: 'analyse-tete-actions' },
        m && (m.fonctions || []).length ? h('button', { type: 'button', class: 'bouton bouton-secondaire', onclick: ouvrirModele }, icone('modele'), 'Voir le modèle') : null,
        h('a', { class: 'bouton bouton-discret', href: `#/agents?analyse=${enc(state.sessionId)}`, title: 'Avancé : rôle, réglages et consignes des agents IA pour cette analyse' }, 'Consignes des agents'))),
    noticeDemo(sess),
    banniereStatut(sess),
    h('div', { id: 'progression', class: 'zone-progression', hidden: true }),
    ongletsAnalyse(),
    h('div', { id: 'panneau-analyse', class: 'panneau-analyse', role: 'tabpanel', 'aria-labelledby': `onglet-${a.onglet}`, tabindex: '-1' }));
  majProgressionAnalyse();
  renderOnglet();
}

function noticeDemo(sess) {
  const d = sess.demo;
  const message = typeof d === 'object' && d ? (d.notice || d.message) : (d === true ? 'Cette analyse rejoue un exemple enregistré ; elle n’a pas été produite à partir de vos données.' : null);
  if (!message) return null;
  return h('aside', { class: 'notice-demo' }, icone('info'),
    h('div', null, h('p', { class: 'notice-titre' }, 'Exemple enregistré'), h('p', null, String(message))));
}

function boutonReprendre(libelle) {
  const b = h('button', { type: 'button', class: 'bouton bouton-principal', onclick: async () => {
    if (state.envoi) return;
    state.envoi = true;
    occuper(b, 'Reprise…');
    try {
      const r = await api.reprendre(state.sessionId, revisionDe(state.session));
      if (r?.job_id) suivreJobSession(String(r.job_id), 'reprise');
      else rechargerAnalyse();
    } catch (e) {
      liberer(b);
      gererErreurMutation(e);
    } finally {
      state.envoi = false;
    }
  } }, libelle);
  return b;
}

function banniereStatut(sess) {
  if (operationEnCours()) return null;
  const k = cleStatut(sess);
  const detail = sess.error || sess.view?.erreur || sess.view?.error;
  const msgDetail = detail ? texte(typeof detail === 'object' ? (detail.message ?? detail) : detail) : null;
  const bloc = (ton, titre, texteBloc, ...actionsBrutes) => {
    const actions = actionsBrutes.filter(Boolean);
    return h('section', { class: `banniere banniere-${ton}`, role: ton === 'rouge' ? 'alert' : null },
    icone(ton === 'neutre' ? 'info' : 'alerte'),
    h('div', { class: 'banniere-corps' },
      h('p', { class: 'banniere-titre' }, titre),
      texteBloc && h('p', null, texteBloc),
      actions.length ? h('div', { class: 'actions' }, actions) : null));
  };
  if (state.analyse.erreurJob) {
    return bloc('rouge', 'Le dernier calcul n’a pas abouti', messageJob(state.analyse.erreurJob),
      revisionDe(sess) != null && k === 'interrompu' ? boutonReprendre('Reprendre l’analyse') : null);
  }
  switch (k) {
    case 'interrompu':
      return bloc('neutre', 'L’analyse a été interrompue', msgDetail || 'Elle peut reprendre là où elle s’était arrêtée.', boutonReprendre('Reprendre l’analyse'));
    case 'echec':
      return bloc('rouge', 'L’analyse a échoué', msgDetail || 'Aucun détail n’a été transmis par l’application.', h('a', { class: 'bouton bouton-secondaire', href: '#/nouvelle' }, 'Nouvelle analyse'));
    case 'incomplet':
      return bloc('ambre', 'Une partie des livrables n’a pas pu être produite', msgDetail || 'Les livrables disponibles restent téléchargeables ci-dessous.');
    case 'refuse':
      return bloc('neutre', 'Cette proposition a été refusée', 'Aucun livrable n’a été produit. Vous pouvez démarrer une nouvelle analyse.',
        h('a', { class: 'bouton bouton-secondaire', href: '#/nouvelle' }, 'Nouvelle analyse'));
    default:
      return null;
  }
}

function ongletsAnalyse() {
  const sess = state.session;
  const m = modele(sess);
  const nbEx = (m?.exigences || []).length;
  // Une vue de diagramme compte une fois, qu'elle existe en PNG, en SVG ou dans les deux formats.
  const fichiers = artefacts(sess);
  const diag = fichiers.filter((a) => a.kind === 'diagram');
  const nbArt = fichiers.length - diag.length + vuesDiagrammes(diag).length;
  const k = cleStatut(sess);
  const relue = k === 'termine' || k === 'incomplet';
  // Les onglets suivent le parcours : Décrire (la demande), Relire (la proposition), Exporter (les fichiers).
  const defs = [
    ['entrees', 'Décrire', 'Votre demande', !!m],
    ['proposition', 'Relire', etapeSA(sess) ? 'Analyse système' : (nbEx ? pluriel(nbEx, 'exigence', 'exigences') : (k === 'revue' ? 'À faire' : 'Proposition')), relue],
    ['livrables', 'Exporter', nbArt ? pluriel(nbArt, 'fichier', 'fichiers') : 'Après accord', nbArt > 0],
  ];
  const liste = h('div', { class: 'etapes-analyse', role: 'tablist', 'aria-label': 'Étapes de l’analyse', onkeydown: (e) => {
    const i = ONGLETS.indexOf(state.analyse.onglet);
    let cible = null;
    if (e.key === 'ArrowRight') cible = ONGLETS[(i + 1) % ONGLETS.length];
    else if (e.key === 'ArrowLeft') cible = ONGLETS[(i + ONGLETS.length - 1) % ONGLETS.length];
    else if (e.key === 'Home') cible = ONGLETS[0];
    else if (e.key === 'End') cible = ONGLETS[ONGLETS.length - 1];
    if (cible) { e.preventDefault(); changerOnglet(cible, true); }
  } });
  defs.forEach(([cle, libelle, compte, fait], i) => {
    const actif = state.analyse.onglet === cle;
    liste.append(h('button', { type: 'button', role: 'tab', id: `onglet-${cle}`, class: `etape-onglet${fait ? ' etape-faite-onglet' : ''}`, 'aria-selected': String(actif), 'aria-controls': 'panneau-analyse', tabindex: actif ? '0' : '-1', onclick: () => changerOnglet(cle, false) },
      h('span', { class: 'etape-num', 'aria-hidden': 'true' }, fait ? icone('check') : String(i + 1)),
      h('span', { class: 'etape-textes' },
        h('span', { class: 'etape-libelle' }, libelle),
        compte && h('span', { class: 'etape-compte' }, compte, fait ? h('span', { class: 'visuellement-cache' }, ' (terminé)') : null))));
  });
  return liste;
}

function changerOnglet(cle, focus) {
  const a = state.analyse;
  a.onglet = cle;
  memoire.ecrire((v) => { (v.etapes ??= {})[state.sessionId] = cle; });
  history.replaceState(null, '', `#/analyse/${enc(state.sessionId)}/${cle}`);
  document.querySelectorAll('.etape-onglet').forEach((b) => {
    const actif = b.id === `onglet-${cle}`;
    b.setAttribute('aria-selected', String(actif));
    b.tabIndex = actif ? 0 : -1;
    if (actif && focus) b.focus();
  });
  renderOnglet();
}

function renderOnglet() {
  const p = document.getElementById('panneau-analyse');
  if (!p) return;
  const o = state.analyse.onglet;
  p.setAttribute('aria-labelledby', `onglet-${o}`);
  p.replaceChildren(o === 'entrees' ? ongletEntrees() : o === 'proposition' ? ongletProposition() : ongletLivrables());
}

function section(titre, ...contenu) {
  return h('section', { class: 'bloc' }, h('h2', { class: 'bloc-titre' }, titre), contenu);
}

function etatSimple(titre, texteEtat, ...actionsBrutes) {
  const actions = actionsBrutes.filter(Boolean);
  return h('div', { class: 'etat-simple' },
    h('p', { class: 'etat-simple-titre' }, titre),
    texteEtat && h('p', { class: 'muet' }, texteEtat),
    actions.length ? h('div', { class: 'actions' }, actions) : null);
}

/* Entrées */

function ongletEntrees() {
  const sess = state.session;
  const m = modele(sess);
  const v = sess.view || {};
  const blocs = [];

  blocs.push(section('Besoin exprimé', m?.besoin
    ? h('p', { class: 'texte-long' }, texte(m.besoin))
    : h('p', { class: 'muet' }, 'Aucune description n’a été retenue pour cette analyse.')));

  const fichiers = Array.isArray(v.fichiers) ? v.fichiers : (v.fichiers && typeof v.fichiers === 'object' ? Object.values(v.fichiers) : []);
  const nomsFichiers = fichiers.map(nomFichier).filter(Boolean);
  if (nomsFichiers.length) {
    blocs.push(section('Fichiers de l’analyse', h('ul', { class: 'liste-simple' }, nomsFichiers.map((n) => h('li', null, icone('document'), n)))));
  }

  const f = fournisseur(sess.provider);
  const faits = [
    ['Scénario', m?.scenario || sess.scenario],
    ['Fournisseur', sess.provider ? (f ? `${libelleFournisseur(f)} (${detailFournisseur(f).split(' · ')[0]})` : sess.provider) : null],
    ['Exigences', m ? String((m.exigences || []).length) : null],
    ['Fonctions proposées', m ? String((m.fonctions || []).length) : null],
    ['Révision', revisionDe(sess)],
    ['Référence', sess.id ?? state.sessionId],
  ].filter(([, x]) => x != null && x !== '');
  blocs.push(section('Repères', h('dl', { class: 'faits' }, faits.map(([k, x]) => [h('dt', null, k), h('dd', { class: k === 'Référence' ? 'ref' : null }, texte(x))]))));

  const decisions = m?.decisions || [];
  if (decisions.length) {
    blocs.push(section('Décisions de revue', h('ol', { class: 'corrections' }, decisions.map((d) =>
      h('li', null, h('p', null, d.verdict === 'accord' ? 'Proposition approuvée' : 'Correction demandée'),
        d.commentaire && h('p', { class: 'texte-long' }, d.commentaire))))));
  }

  const journal = Array.isArray(v.journal) ? v.journal : (Array.isArray(sess.steps) ? sess.steps : []);
  if (journal.length) {
    blocs.push(h('details', { class: 'accordeon' },
      h('summary', null, `Historique de l’analyse (${journal.length})`),
      h('ol', { class: 'journal' }, journal.slice(-80).map((j) => h('li', null, libelleEtape(j))))));
  }

  const appels = v.consommation;
  if (!sess.demo && Array.isArray(appels) && appels.length) {
    const total = (cle) => appels.reduce((somme, appel) => somme + (Number(appel[cle]) || 0), 0);
    const jetons = total('entree') + total('sortie');
    const estimation = appels.some((appel) => appel.estime) ? ' estimés' : '';
    blocs.push(h('details', { class: 'accordeon' },
      h('summary', null, 'Consommation du fournisseur'),
      h('p', { class: 'muet' }, `${pluriel(appels.length, 'appel', 'appels')} · ${jetons.toLocaleString('fr-FR')} jetons${estimation}`)));
  }
  return h('div', { class: 'entrees' }, blocs);
}

/* Proposition */

function anomaliesPour(ids) {
  const set = new Set(ids);
  return anomaliesDe(state.session).filter((a) => elementsAnomalie(a).some((x) => set.has(x)));
}

function itemAnomalie(a, idx) {
  const type = typeAnomalie(a);
  const elements = elementsAnomalie(a);
  const niveau = a && typeof a === 'object' ? String(a.niveau ?? '') : '';
  return h('li', { class: 'point' },
    h('div', { class: 'point-tete' },
      type && h('span', { class: 'badge badge-ambre' }, type),
      niveau === 'structure' && h('span', { class: 'badge badge-neutre' }, 'Structure'),
      niveau === 'tracabilite' && h('span', { class: 'badge badge-neutre' }, 'Traçabilité'),
      a?.preexistante === true && h('span', { class: 'badge badge-neutre' }, 'Déjà dans le modèle fourni'),
      h('p', { class: 'point-texte' }, texteAnomalie(a))),
    elements.length ? h('p', { class: 'point-elements' }, 'Concerne : ', elements.map((id, i) => [
      i ? ', ' : '',
      idx?.exigences.has(id)
        ? h('button', { type: 'button', class: 'lien-texte', onclick: () => selectionnerExigence(id, true) }, idx.nom(id))
        : h('span', null, idx ? idx.nom(id) : id),
    ])) : null);
}

function ongletProposition() {
  const sess = state.session;
  const m = modele(sess);
  const idx = state.analyse.idx;
  if (!m) {
    return etatSimple(
      cleStatut(sess) === 'calcul' ? 'La proposition est en cours de préparation' : 'Aucune proposition disponible',
      cleStatut(sess) === 'calcul' ? 'Elle apparaîtra ici dès que le calcul aura terminé.' : 'L’application n’a pas transmis de proposition pour cette analyse.');
  }
  const exigences = (m.exigences || []).filter((e) => e && e.id != null);
  const a = state.analyse;
  if (!exigences.some((e) => String(e.id) === a.selection)) a.selection = exigences[0] ? String(exigences[0].id) : null;
  const anomalies = anomaliesDe(sess);
  const decidable = sess.view?.en_pause === true && !operationEnCours();

  const resume = anomalies.length
    ? h('details', { class: 'points-resume', open: true },
      h('summary', null, icone('alerte'), h('span', null, pluriel(anomalies.length, 'point à examiner', 'points à examiner')),
        h('span', { class: 'points-resume-aide' }, 'signalés par les contrôles automatiques')),
      h('ul', { class: 'points', role: 'list' }, anomalies.map((x) => itemAnomalie(x, idx))))
    : h('p', { class: 'points-aucun' }, icone('check'), 'Les contrôles automatiques n’ont signalé aucun point. Votre relecture reste nécessaire.');

  const doc = h('div', { class: 'lecture-doc', id: 'lecture-doc' });
  // pas à pas, étape de l'analyse système : fonctions et échanges à relire ; pas encore d'exigence à relire une à
  // une (S3 : celles du modèle d'entrée restent montrées)
  const grille = etapeSA(sess) && !exigences.length ? blocAnalyseSysteme(m, idx)
    : h('div', { class: 'lecture-grille' }, panneauExigences(exigences, idx), doc);
  const wrap = h('div', { class: 'proposition' },
    orientationRelecture(sess, decidable),
    blocModifications(sess),
    syntheseProposition(m, anomalies, etapeSA(sess)),
    resume,
    grille,
    ensembleProposition(m, idx));
  if (decidable) wrap.append(barreDecision(sess, anomalies));
  remplirLecture(doc);
  return wrap;
}

/* Modification d'une analyse exportée : demande de l'ingénieur, analyse d'origine et, à la relecture, éléments
   ajoutés, modifiés et supprimés par rapport à la version approuvée (le reste doit être inchangé). */
function valeurModification(valeur) {
  if (valeur == null || valeur === '' || (Array.isArray(valeur) && !valeur.length)) return 'Aucun';
  return typeof valeur === 'object' ? JSON.stringify(valeur) : String(valeur);
}

function blocModifications(sess) {
  if (!sess.revised_from) return null;
  const c = sess.changes;
  const groupes = [['ajoutes', 'Ajouté', 'Ajoutés'], ['modifies', 'Modifié', 'Modifiés'], ['supprimes', 'Supprimé', 'Supprimés']];
  const listes = c ? groupes.filter(([cle]) => (c[cle] || []).length).map(([cle, un, plusieurs]) =>
    h('div', { class: `modifs-groupe modifs-${cle}` },
      h('p', { class: 'modifs-titre' }, `${c[cle].length > 1 ? plusieurs : un} (${c[cle].length})`),
      h('ul', { role: 'list' }, c[cle].map((x) => h('li', null,
        h('span', null, `${x.type} ${x.id} ${x.nom || ''}`.trim()),
        x.details?.length ? h('details', { class: 'modifs-detail' },
          h('summary', null, 'Voir les valeurs avant et après'),
          x.details.map((d) => h('div', { class: 'modifs-champ' },
            h('strong', null, humaniser(String(d.champ))),
            h('p', null, h('span', { class: 'muet' }, 'Avant : '), valeurModification(d.avant)),
            h('p', null, h('span', { class: 'muet' }, 'Après : '), valeurModification(d.apres))))) : null))))) : [];
  return h('section', { class: 'modifs', 'aria-labelledby': 'modifs-titre' },
    h('h2', { id: 'modifs-titre', class: 'titre-section' }, 'Modification d’une analyse exportée'),
    sess.change_request && h('p', null, h('strong', null, 'Votre demande : '), String(sess.change_request)),
    sess.revision_scope === 'document' && h('p', { class: 'aide' }, 'Rédaction seulement : le modèle et les exigences sont conservés. Après votre accord, relisez la nouvelle spécification dans les livrables.'),
    h('p', { class: 'aide' }, 'Repart de la version approuvée de ',
      h('a', { href: `#/analyse/${enc(sess.revised_from)}/livrables` }, 'l’analyse d’origine'),
      ', qui reste inchangée avec ses fichiers.'),
    c ? (listes.length
      ? h('div', { class: 'modifs-listes' }, listes)
      : h('p', { class: 'alerte-douce' }, icone('alerte'), 'Aucun changement des éléments du modèle détecté. La rédaction de la spécification est produite après l’accord et reste à relire.'))
      : null,
    c && listes.length ? h('p', { class: 'aide' }, 'Cette comparaison porte sur les éléments du modèle. Vérifiez les changements proposés ; la rédaction de la spécification est produite après l’accord et reste à relire.') : null,
    c?.titre ? h('p', { class: 'aide' }, `Titre : ${c.titre.avant} → ${c.titre.apres}`) : null);
}

/* Après l'export : décrire une modification (contenu du Word, des exigences ou du modèle) ; l'IA repart de la
   version approuvée, la nouvelle proposition est relue et approuvée avant tout nouveau fichier. */
function blocModifier(sess) {
  const k = cleStatut(sess);
  if (k !== 'termine' && k !== 'incomplet') return null;
  if (!sess.revisable) {
    return sess.demo ? h('p', { class: 'aide' }, 'Un exemple enregistré ne se modifie pas : configurez une IA dans les réglages pour faire évoluer vos propres analyses.') : null;
  }
  const bouton = h('button', { type: 'button', class: 'bouton bouton-secondaire', 'aria-haspopup': 'dialog',
    onclick: () => ouvrirModification(sess, bouton) }, 'Demander une modification');
  return h('section', { class: 'bloc', 'aria-labelledby': 'modifier-titre' },
    h('h2', { id: 'modifier-titre', class: 'bloc-titre' }, 'Faire évoluer cette analyse'),
    h('p', { class: 'muet' }, 'Le modèle Capella, les exigences ou la spécification Word ne vous conviennent pas, ou vous voulez les mettre à jour ? Décrivez la modification : l’IA repart de la version approuvée pour proposer les changements. Vous relirez la nouvelle proposition, avec la liste des changements, avant que de nouveaux fichiers soient créés. Cette analyse et ses fichiers restent inchangés.'),
    h('div', { class: 'actions' }, bouton),
    h('p', { class: 'aide' }, 'Vous avez modifié le projet dans Capella ? ',
      h('a', { href: '#/nouvelle' }, 'Déposer le projet modifié dans une nouvelle analyse'),
      ' pour partir de cette copie (scénario S3). Les retouches locales d’un Word ne sont pas synchronisées automatiquement.'));
}

function ouvrirModification(sess, declencheur) {
  if (state.envoi) return;
  const erreur = h('p', { class: 'erreur-formulaire', role: 'alert', hidden: true });
  const zone = h('textarea', { id: 'demande-modification', class: 'champ champ-texte', rows: 5, required: true, 'aria-describedby': 'modification-aide',
    placeholder: 'Par exemple : ajouter une fonction « Enregistrer la vidéo » réalisée par le drone, reliée à REQ-004 ; dans la spécification, détailler le contexte opérationnel.' });
  const portee = h('select', { id: 'portee-modification', class: 'champ', 'aria-describedby': 'portee-modification-aide' },
    h('option', { value: 'model' }, 'Modèle Capella et exigences'),
    h('option', { value: 'document' }, 'Rédaction de la spécification seulement'));
  const envoyer = h('button', { type: 'submit', class: 'bouton bouton-principal' }, 'Préparer la modification');
  const fermer = () => { if (!state.envoi) dialogue.close(); };
  const dialogue = h('dialog', { class: 'modale', 'aria-labelledby': 'modification-titre' },
    h('form', { class: 'modale-corps', novalidate: true, onsubmit: async (e) => {
      e.preventDefault();
      if (state.envoi) return;
      const comment = zone.value.trim();
      if (comment.length < 10) {
        erreur.textContent = 'Précisez ce qui doit changer (quelques mots au moins).';
        erreur.hidden = false;
        zone.focus();
        return;
      }
      state.envoi = true;
      erreur.hidden = true;
      occuper(envoyer, 'Envoi…');
      try {
        const corps = { comment, revision: revisionDe(sess), scope: portee.value };
        if (portee.value === 'model' && pasAPas()) corps.step_by_step = true;
        const r = await api.modifier(state.sessionId, corps);
        state.envoi = false;
        dialogue.close();
        allerPreparation(r);
      } catch (err) {
        state.envoi = false;
        liberer(envoyer);
        if (err.data?.error?.code === 'stale_revision') { dialogue.close(); gererErreurMutation(err); }
        else { erreur.textContent = err.message; erreur.hidden = false; }
      } finally {
        state.envoi = false;
      }
    } },
    h('div', { class: 'modale-tete' },
      h('h2', { id: 'modification-titre', class: 'modale-titre' }, 'Faire évoluer cette analyse'),
      h('button', { type: 'button', class: 'bouton-icone', 'aria-label': 'Fermer', onclick: fermer }, icone('fermer'))),
    h('p', { class: 'muet' }, 'Une nouvelle analyse repart de la version approuvée, avec la même IA. Les nouveaux livrables sont produits après votre accord. Les fichiers de la version précédente restent disponibles.'),
    h('label', { class: 'etiquette', for: 'portee-modification' }, 'Ce que vous souhaitez modifier'),
    portee,
    h('p', { class: 'aide', id: 'portee-modification-aide' }, 'Rédaction seulement : introduction, contexte et descriptions des capacités. Le modèle et les exigences sont conservés sans rappeler leurs agents. Pour changer le texte d’une exigence, choisissez « Modèle Capella et exigences ».'),
    h('label', { class: 'etiquette', for: 'demande-modification' }, 'Que faut-il changer ?'),
    zone,
    h('p', { class: 'aide', id: 'modification-aide' }, 'Nommez les éléments concernés (FCT-, REQ-…) et la modification souhaitée. Cette action reprend la version enregistrée dans l’atelier ; elle ne lit pas les modifications faites dans un fichier sur votre ordinateur.'),
    erreur,
    h('div', { class: 'actions actions-fin' }, h('button', { type: 'button', class: 'bouton bouton-discret', onclick: fermer }, 'Annuler'), envoyer)));
  dialogue.addEventListener('cancel', (e) => { if (state.envoi) e.preventDefault(); });
  dialogue.addEventListener('close', () => {
    dialogue.remove();
    if (declencheur?.isConnected) declencheur.focus();
  });
  document.body.append(dialogue);
  dialogue.showModal();
  zone.focus();
}

/* Pas à pas, étape de l'analyse système : fonctions (acteur qui les réalise, fonction mère) et échanges, ouverts
   d'emblée ; le schéma par acteur reste dans « Voir le modèle ». */
function blocAnalyseSysteme(m, idx) {
  const fonctions = (m.fonctions || []).filter((f) => f && f.id != null);
  const echanges = (m.echanges || []).filter((x) => x && x.id != null);
  const liste = (items, rendu) => h('ul', { class: 'capacites', role: 'list' }, items.map(rendu));
  return h('section', { class: 'ensemble', 'aria-labelledby': 'analyse-titre' },
    h('div', { class: 'section-tete' },
      h('h2', { id: 'analyse-titre', class: 'titre-section' }, 'Analyse système proposée'),
      aideTerme('fonction')),
    h('p', { class: 'aide' }, 'Vérifiez les fonctions, qui les réalise et les échanges entre elles. ',
      h('button', { type: 'button', class: 'bouton bouton-discret', onclick: ouvrirModele }, icone('modele'), 'Voir le schéma')),
    h('details', { class: 'accordeon', open: true },
      h('summary', null, 'Fonctions', h('span', { class: 'compte' }, String(fonctions.length))),
      liste(fonctions, (f) => h('li', null,
        h('p', { class: 'fonction-nom' }, `${f.id} ${f.nom || ''}`.trim()),
        h('p', { class: 'fonction-meta' }, [`réalisée par ${idx.nom(f.allouee_a || 'Systeme')}`,
          f.parent ? `sous-fonction de ${idx.nom(f.parent)}` : null].filter(Boolean).join(' · '))))),
    echanges.length ? h('details', { class: 'accordeon', open: echanges.length <= 15 },
      h('summary', null, 'Échanges', h('span', { class: 'compte' }, String(echanges.length))),
      liste(echanges, (x) => h('li', null,
        h('p', { class: 'fonction-nom' }, String(x.nom || x.id)),
        h('p', { class: 'fonction-meta' }, `${idx.nom(x.source_fct)} → ${idx.nom(x.cible_fct)}`)))) : null);
}

/* En tête de la relecture : ce que l'on attend de l'ingénieur, en une phrase. */
function orientationRelecture(sess, decidable) {
  const k = cleStatut(sess);
  const [titre, texteOrientation] = decidable && etapeSA(sess)
    ? ['Étape 1 sur 2 : vérifiez l’analyse système.',
      'Génération pas à pas : voici les fonctions, les échanges, les capacités et les chaînes, avant que l’IA ne rédige les exigences. Si quelque chose ne va pas, demandez une correction ; sinon, validez pour lancer l’agent Exigences. Aucun fichier n’est créé à cette étape.']
    : decidable
    ? ['Voici la proposition. Vérifiez-la, puis choisissez.',
      'Pour chaque exigence, regardez si les fonctions proposées y répondent bien. Si quelque chose ne va pas, demandez une correction ; sinon, approuvez pour créer les fichiers.']
    : k === 'termine' || k === 'incomplet'
      ? ['Proposition approuvée', 'Cette version a servi à créer les fichiers de l’étape « Exporter ». Elle reste consultable ici.']
      : k === 'refuse'
        ? ['Proposition refusée', 'Aucun fichier n’a été créé à partir de cette version.']
        : ['Proposition en lecture seule', 'Aucune décision n’est attendue sur cette version pour le moment.'];
  return h('header', { class: 'orientation' },
    h('h2', { class: 'orientation-titre' }, titre),
    h('p', { class: 'orientation-texte' }, texteOrientation));
}

/* Synthèse en quatre chiffres, chacun avec sa définition. */
function syntheseProposition(m, anomalies, sa = false) {
  const fonctions = (m.fonctions || []).filter((f) => f && f.id != null);
  const exigences = (m.exigences || []).filter((e) => e && e.id != null);
  const liens = (m.liens || []).filter((l) => l && l.exigence != null && l.fonction != null);
  const chiffre = (valeur, libelle, cle, alerte) => h('div', { class: `synthese-item${alerte ? ' synthese-alerte' : ''}` },
    h('dt', null, libelle, aideTerme(cle)),
    h('dd', null, String(valeur)));
  if (sa) {   // pas à pas : analyse système seule, les exigences viendront après la validation
    const n = (cle) => (m[cle] || []).filter((x) => x && x.id != null).length;
    const [nx, nc, nch] = [n('echanges'), n('capacites'), n('chaines')];
    return h('dl', { class: 'synthese', 'aria-label': 'Synthèse de l’analyse système' },
      chiffre(fonctions.length, fonctions.length > 1 ? 'Fonctions' : 'Fonction', 'fonction'),
      chiffre(nx, nx > 1 ? 'Échanges' : 'Échange', 'echange'),
      chiffre(nc + nch, `Capacités et chaînes`, 'capacite'),
      chiffre(anomalies.length, anomalies.length > 1 ? 'Points à examiner' : 'Point à examiner', 'point', anomalies.length > 0));
  }
  return h('dl', { class: 'synthese', 'aria-label': 'Synthèse de la proposition' },
    chiffre(fonctions.length, fonctions.length > 1 ? 'Fonctions' : 'Fonction', 'fonction'),
    chiffre(exigences.length, exigences.length > 1 ? 'Exigences' : 'Exigence', 'exigence'),
    chiffre(liens.length, liens.length > 1 ? 'Liens' : 'Lien', 'lien'),
    chiffre(anomalies.length, anomalies.length > 1 ? 'Points à examiner' : 'Point à examiner', 'point', anomalies.length > 0));
}

function panneauExigences(exigences, idx) {
  const vide = h('p', { class: 'muet exigences-vide', hidden: true }, 'Aucune exigence ne correspond.');
  const ul = h('ul', { class: 'exigences', role: 'list', id: 'liste-exigences', onkeydown: (e) => {
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
    const boutons = [...ul.querySelectorAll('li:not([hidden]) .exigence-item')];
    const i = boutons.indexOf(document.activeElement);
    if (i < 0) return;
    e.preventDefault();
    boutons[Math.min(boutons.length - 1, Math.max(0, i + (e.key === 'ArrowDown' ? 1 : -1)))].focus();
  } });
  exigences.forEach((e) => {
    const id = String(e.id);
    const fcts = idx.fctParExigence.get(id) || [];
    const nbPoints = anomaliesPour([id]).length;
    ul.append(h('li', { 'data-filtre': `${e.nom || ''} ${e.texte || ''} ${id}`.toLowerCase() },
      h('button', { type: 'button', class: 'exigence-item', 'data-id': id, 'aria-current': id === state.analyse.selection ? 'true' : null, onclick: () => selectionnerExigence(id, false) },
        h('span', { class: 'exigence-item-nom' }, String(e.nom || tronque(e.texte, 90) || id)),
        h('span', { class: 'exigence-item-meta' },
          h('span', { class: 'ref' }, id),
          fcts.length ? h('span', null, pluriel(fcts.length, 'fonction', 'fonctions')) : h('span', { class: 'marque-ambre' }, 'aucune fonction'),
          nbPoints ? h('span', { class: 'marque-ambre' }, pluriel(nbPoints, 'point', 'points')) : null))));
  });
  const filtre = exigences.length > 6 ? h('input', { type: 'search', class: 'champ champ-compact', placeholder: 'Filtrer les exigences', 'aria-label': 'Filtrer les exigences', 'aria-controls': 'liste-exigences', oninput: (e) => {
    const q = e.target.value.trim().toLowerCase();
    let visibles = 0;
    ul.querySelectorAll('li').forEach((li) => {
      const ok = !q || li.dataset.filtre.includes(q);
      li.hidden = !ok;
      if (ok) visibles += 1;
    });
    vide.hidden = visibles > 0;
  } }) : null;
  return h('nav', { class: 'exigences-panneau', 'aria-label': 'Exigences' },
    h('h2', { class: 'exigences-titre' }, 'Exigences', h('span', { class: 'compte' }, String(exigences.length))),
    h('p', { class: 'aide exigences-aide' }, 'Choisissez une exigence pour voir les fonctions qui y répondent.'),
    filtre,
    exigences.length ? ul : h('p', { class: 'muet' }, 'Aucune exigence n’a été identifiée dans la source.'),
    vide);
}

function selectionnerExigence(id, defiler) {
  state.analyse.selection = id;
  memoire.ecrire((v) => { (v.selections ??= {})[state.sessionId] = id; });
  document.querySelectorAll('.exigence-item').forEach((b) => {
    if (b.dataset.id === id) {
      b.setAttribute('aria-current', 'true');
      if (defiler) b.scrollIntoView({ block: 'nearest' });
    } else b.removeAttribute('aria-current');
  });
  const doc = document.getElementById('lecture-doc');
  if (!doc) return;
  remplirLecture(doc);
  if (defiler || window.matchMedia('(max-width: 860px)').matches) {
    doc.scrollIntoView({ behavior: mouvementReduit() ? 'auto' : 'smooth', block: 'start' });
  }
}

function libelleAllocation(f, idx) {
  if (f.allouee_a == null || f.allouee_a === '') return null;
  return idx.nom(f.allouee_a);
}

function itemFonction(f, idx) {
  const id = String(f.id);
  const allocation = libelleAllocation(f, idx);
  const parent = f.parent != null && f.parent !== '' ? idx.nom(f.parent) : null;
  const entrants = idx.entrants.get(id) || [];
  const sortants = idx.sortants.get(id) || [];
  const flux = [
    ...entrants.map((x) => ['Reçoit', x.nom, 'de', idx.nom(x.source_fct)]),
    ...sortants.map((x) => ['Transmet', x.nom, 'à', idx.nom(x.cible_fct)]),
  ];
  return h('li', { class: 'fonction' },
    h('p', { class: 'fonction-nom' }, String(f.nom || id)),
    h('p', { class: 'fonction-meta' },
      [allocation ? `Réalisée par ${allocation}` : 'Non allouée', parent ? `sous-fonction de ${parent}` : null].filter(Boolean).join(' · '),
      h('span', { class: 'ref' }, ` · ${id}`)),
    flux.length ? h('ul', { class: 'flux' }, flux.map(([verbe, nom, prep, autre]) => h('li', null,
      `${verbe} `, h('q', null, String(nom || 'échange sans nom')), ` ${prep} ${autre}`))) : null);
}

function remplirLecture(doc) {
  const idx = state.analyse.idx;
  const id = state.analyse.selection;
  const e = id != null ? idx.exigences.get(id) : null;
  if (!e) {
    doc.replaceChildren(etatSimple('Aucune exigence à afficher', 'Les fonctions proposées restent consultables avec « Voir le modèle ».'));
    return;
  }
  const fctIds = idx.fctParExigence.get(id) || [];
  const fcts = fctIds.map((fid) => idx.fonctions.get(fid) || { id: fid, nom: fid });
  const ensembleFct = new Set(fctIds);
  const caps = [...new Set(fctIds.flatMap((fid) => idx.capsParFct.get(fid) || []))].map((cid) => idx.tous.get(cid)).filter(Boolean);
  const m = modele(state.session);
  const contraintes = (m.contraintes || []).filter((c) => c && idsDe(c.elements).some((x) => x === id || ensembleFct.has(x)));
  const points = anomaliesPour([id, ...fctIds]);

  doc.replaceChildren(h('article', { class: 'document', 'aria-labelledby': 'doc-titre' },
    h('header', { class: 'document-tete' },
      h('p', { class: 'surtitre' }, 'Exigence ', h('span', { class: 'ref' }, id)),
      h('h2', { id: 'doc-titre', class: 'document-titre' }, String(e.nom || 'Exigence sans titre'))),
    h('figure', { class: 'citation' },
      h('figcaption', null, e.source === 'import' ? 'Exigence importée du modèle' : 'Texte de l’exigence'),
      h('blockquote', { class: 'citation-texte' }, e.texte ? String(e.texte) : 'Texte source non transmis.'),
      h('p', { class: 'citation-note' }, 'Texte de la révision en cours de lecture.')),
    points.length ? h('section', { class: 'document-section' },
      h('h3', null, 'Points à examiner'),
      h('ul', { class: 'points', role: 'list' }, points.map((x) => itemAnomalie(x, idx)))) : null,
    h('section', { class: 'document-section' },
      h('div', { class: 'document-section-tete' },
        h('h3', null, 'Fonctions qui y répondent', h('span', { class: 'compte' }, String(fcts.length))),
        aideTerme('lien')),
      fcts.length
        ? h('ul', { class: 'fonctions', role: 'list' }, fcts.map((f) => itemFonction(f, idx)))
        : h('p', { class: 'alerte-douce' }, icone('alerte'), 'Aucune fonction n’est liée à cette exigence dans la proposition.')),
    caps.length ? h('section', { class: 'document-section' },
      h('h3', null, 'Capacités concernées'),
      h('ul', { class: 'liste-simple' }, caps.map((c) => h('li', null, h('span', null, String(c.nom || c.id)), h('span', { class: 'ref' }, ` · ${c.id}`))))) : null,
    contraintes.length ? h('section', { class: 'document-section' },
      h('h3', null, 'Contraintes associées'),
      h('ul', { class: 'contraintes', role: 'list' }, contraintes.map((c) => itemContrainte(c, idx)))) : null));
}

function itemContrainte(c, idx) {
  const elements = idsDe(c.elements);
  return h('li', { class: 'contrainte' },
    h('p', { class: 'contrainte-nom' }, String(c.nom || c.id)),
    c.texte && h('p', { class: 'texte-long' }, String(c.texte)),
    h('p', { class: 'fonction-meta' }, [c.origine ? `Origine : ${texte(c.origine)}` : null, elements.length ? `Porte sur : ${elements.map((x) => idx.nom(x)).join(', ')}` : null].filter(Boolean).join(' · ')));
}

function ensembleProposition(m, idx) {
  const caps = (m.capacites || []).filter(Boolean);
  const contraintes = (m.contraintes || []).filter(Boolean);
  const chaines = (m.chaines || []).filter(Boolean);
  const decisions = (m.decisions || []).filter(Boolean);
  const acc = (titre, n, contenu) => (n ? h('details', { class: 'accordeon' }, h('summary', null, titre, h('span', { class: 'compte' }, String(n))), contenu) : null);
  const items = [
    acc('Capacités', caps.length, h('ul', { class: 'capacites', role: 'list' }, caps.map((c) => {
      const fcts = idsDe(c.fonctions);
      return h('li', null,
        h('p', { class: 'fonction-nom' }, String(c.nom || c.id)),
        h('p', { class: 'fonction-meta' }, fcts.length ? fcts.map((f) => idx.nom(f)).join(', ') : 'Aucune fonction rattachée'));
    }))),
    acc('Contraintes', contraintes.length, h('ul', { class: 'contraintes', role: 'list' }, contraintes.map((c) => itemContrainte(c, idx)))),
    acc('Chaînes fonctionnelles', chaines.length, h('ul', { class: 'capacites', role: 'list' }, chaines.map((c) => h('li', null,
      h('p', { class: 'fonction-nom' }, String(c.nom || c.id)),
      h('p', { class: 'fonction-meta' }, [idsDe(c.fonctions).map((f) => idx.nom(f)).join(' → '), c.capacite ? `capacité : ${idx.nom(c.capacite)}` : null].filter(Boolean).join(' · ')))))),
    acc('Décisions de conception', decisions.length, h('ul', { class: 'liste-decisions' }, decisions.map((d) => h('li', { class: 'texte-long' }, texte(d))))),
  ].filter(Boolean);
  if (!items.length) return null;
  return h('section', { class: 'ensemble', 'aria-labelledby': 'ensemble-titre' },
    h('div', { class: 'section-tete' },
      h('h2', { id: 'ensemble-titre', class: 'titre-section' }, 'Autres éléments de la proposition'),
      aideTerme('capacite')),
    h('p', { class: 'aide' }, 'Capacités, chaînes de fonctions et contraintes, à ouvrir si besoin.'),
    items);
}

/* Décision */

function barreDecision(sess, anomalies) {
  const rev = revisionDe(sess);
  const pause = sess.view?.pause;
  const messagePause = pause && typeof pause === 'object' ? (pause.message || pause.question) : null;
  const boutonCorr = h('button', { type: 'button', class: 'bouton bouton-secondaire', 'aria-haspopup': 'dialog', onclick: () => ouvrirCorrection(sess, boutonCorr) }, 'Demander une correction');
  const sa = etapeSA(sess);
  const boutonAccord = sa
    ? h('button', { type: 'button', class: 'bouton bouton-principal', onclick: () => validerAnalyseSysteme(rev, boutonAccord) }, 'Valider l’analyse système')
    : h('button', { type: 'button', class: 'bouton bouton-principal', 'aria-haspopup': 'dialog', onclick: () => ouvrirApprobation(sess, anomalies, boutonAccord) }, 'Approuver et créer les fichiers');

  return h('section', { class: 'decision', 'aria-labelledby': 'decision-titre' },
    h('div', { class: 'decision-ligne' },
      h('div', { class: 'decision-texte' },
        h('h2', { id: 'decision-titre', class: 'decision-titre' }, sa ? 'Votre décision sur l’analyse système' : 'Votre décision'),
        sa && h('p', { class: 'decision-message' }, 'Valider lance l’agent Exigences sur cette analyse système ; vous relirez ensuite la proposition complète avant la création des fichiers.'),
        h('p', { class: 'decision-meta' }, [libelleRevision(rev), anomalies.length ? pluriel(anomalies.length, 'point à examiner', 'points à examiner') : 'aucun point signalé'].filter(Boolean).join(' · ')),
        messagePause && h('p', { class: 'decision-message' }, texte(messagePause))),
      h('div', { class: 'decision-actions' }, boutonCorr, boutonAccord)));
}

/* Pas à pas : accord sur l'analyse système. Aucun fichier n'est créé (seule la validation finale le peut), d'où
   l'absence de la fenêtre de confirmation de l'approbation. */
async function validerAnalyseSysteme(rev, bouton) {
  if (state.envoi) return;
  state.envoi = true;
  occuper(bouton, 'Envoi…');
  try {
    const r = await api.decision(state.sessionId, { verdict: 'accord', comment: '', revision: rev });
    if (r?.job_id) suivreJobSession(String(r.job_id), 'accord-sa');
    else rechargerAnalyse();
  } catch (err) {
    liberer(bouton);
    if (err.status === 409) gererErreurMutation(err);
    else notifier(err.message, 'erreur');
  } finally {
    state.envoi = false;
  }
}

/* Demande de correction : commentaire obligatoire, envoyé comme refus de cette révision. */
function ouvrirCorrection(sess, declencheur) {
  if (state.envoi) return;
  const rev = revisionDe(sess);
  const erreur = h('p', { class: 'erreur-formulaire', role: 'alert', hidden: true });
  const zone = h('textarea', { id: 'commentaire-correction', class: 'champ champ-texte', rows: 5, required: true, 'aria-describedby': 'correction-aide',
    placeholder: 'Par exemple : la fonction « Surveiller la batterie » devrait être réalisée par le drone, pas par la station sol.' });
  const envoyer = h('button', { type: 'submit', class: 'bouton bouton-principal' }, 'Envoyer la demande');
  const annuler = h('button', { type: 'button', class: 'bouton bouton-discret', onclick: () => { if (!state.envoi) dialogue.close(); } }, 'Annuler');
  const dialogue = h('dialog', { class: 'modale', 'aria-labelledby': 'correction-titre' },
    h('form', { class: 'modale-corps', novalidate: true, onsubmit: async (e) => {
      e.preventDefault();
      if (state.envoi) return;
      const comment = zone.value.trim();
      if (comment.length < 10) {
        erreur.textContent = 'Précisez ce qui doit changer (quelques mots au moins).';
        erreur.hidden = false;
        zone.focus();
        return;
      }
      state.envoi = true;
      erreur.hidden = true;
      annuler.disabled = true;
      occuper(envoyer, 'Envoi…');
      try {
        const r = await api.decision(state.sessionId, { verdict: 'refus', comment, revision: rev });
        state.envoi = false;
        dialogue.close();
        if (r?.job_id) suivreJobSession(String(r.job_id), 'refus');
        else rechargerAnalyse();
      } catch (err) {
        state.envoi = false;
        liberer(envoyer);
        annuler.disabled = false;
        if (err.status === 409) { dialogue.close(); gererErreurMutation(err); }
        else { erreur.textContent = err.message; erreur.hidden = false; }
      } finally {
        state.envoi = false;
      }
    } },
    h('div', { class: 'modale-tete' },
      h('h2', { id: 'correction-titre', class: 'modale-titre' }, 'Demander une correction'),
      h('button', { type: 'button', class: 'bouton-icone', 'aria-label': 'Fermer', onclick: () => { if (!state.envoi) dialogue.close(); } }, icone('fermer'))),
    h('p', { class: 'muet' }, sess.revision_scope === 'document'
      ? 'Votre demande de rédaction sera mise à jour. Le modèle et les exigences restent inchangés ; un nouvel accord sera nécessaire avant de produire les fichiers.'
      : `${etapeSA(sess) ? 'L’agent SA préparera une nouvelle analyse système' : 'Les agents prépareront une nouvelle révision'} en tenant compte de votre demande. Rien n’est exporté${rev != null ? ` ; la ${libelleRevision(rev).toLowerCase()} reste consultable` : ''}.`),
    h('label', { class: 'etiquette', for: 'commentaire-correction' }, 'Que faut-il corriger ?'),
    zone,
    h('p', { class: 'aide', id: 'correction-aide' }, 'Nommez l’élément concerné et la modification souhaitée.'),
    erreur,
    h('div', { class: 'actions actions-fin' }, annuler, envoyer)));
  dialogue.addEventListener('cancel', (e) => { if (state.envoi) e.preventDefault(); });
  dialogue.addEventListener('close', () => {
    dialogue.remove();
    if (declencheur?.isConnected) declencheur.focus();
  });
  document.body.append(dialogue);
  dialogue.showModal();
  zone.focus();
}

function ouvrirApprobation(sess, anomalies, declencheur) {
  if (state.envoi) return;
  const rev = revisionDe(sess);
  const caseConfirm = h('input', { type: 'checkbox', id: 'confirmer-approbation' });
  const commentaire = h('textarea', { id: 'commentaire-accord', class: 'champ champ-texte', rows: 2 });
  const erreur = h('p', { class: 'erreur-formulaire', role: 'alert', hidden: true });
  const valider = h('button', { type: 'submit', class: 'bouton bouton-principal', disabled: true }, 'Approuver et créer les fichiers');
  caseConfirm.addEventListener('change', () => { valider.disabled = !caseConfirm.checked || state.envoi; });

  const dialogue = h('dialog', { class: 'modale', 'aria-labelledby': 'approbation-titre' },
    h('form', { class: 'modale-corps', novalidate: true, onsubmit: async (e) => {
      e.preventDefault();
      if (state.envoi || !caseConfirm.checked) return;
      state.envoi = true;
      erreur.hidden = true;
      occuper(valider, 'Envoi…');
      try {
        const corps = { verdict: 'accord', comment: commentaire.value.trim(), revision: rev };
        const r = await api.decision(state.sessionId, corps);
        dialogue.close();
        if (r?.job_id) suivreJobSession(String(r.job_id), 'accord');
        else rechargerAnalyse();
      } catch (err) {
        liberer(valider);
        if (err.status === 409) { dialogue.close(); gererErreurMutation(err); }
        else { erreur.textContent = err.message; erreur.hidden = false; }
      } finally {
        state.envoi = false;
      }
    } },
    h('div', { class: 'modale-tete' },
      h('h2', { id: 'approbation-titre', class: 'modale-titre' }, 'Approuver la proposition'),
      h('button', { type: 'button', class: 'bouton-icone', 'aria-label': 'Fermer', onclick: () => { if (!state.envoi) dialogue.close(); } }, icone('fermer'))),
    h('p', { class: 'muet' }, 'Votre accord déclenche la création du modèle Capella et de la spécification à partir de cette version exacte.'),
    h('ul', { class: 'recap' },
      h('li', null, icone('check'), h('span', null, 'Le modèle Capella est produit sur une copie. Vos fichiers sources ne sont pas modifiés.')),
      h('li', null, icone('check'), h('span', null, `Vous approuvez la version actuellement affichée${rev != null ? ` (${libelleRevision(rev).toLowerCase()})` : ''}.`)),
      h('li', { class: anomalies.length ? 'recap-ambre' : null }, icone(anomalies.length ? 'alerte' : 'check'),
        h('span', null, anomalies.length
          ? `${pluriel(anomalies.length, 'point reste ouvert', 'points restent ouverts')}. Examinez-les avant de confirmer : ils ne seront pas corrigés automatiquement et les erreurs structurelles restent bloquantes.`
          : 'Aucun point n’a été signalé par les contrôles automatiques.'))),
    h('label', { class: 'etiquette', for: 'commentaire-accord' }, 'Commentaire ', h('span', { class: 'facultatif' }, '(facultatif)')),
    commentaire,
    h('label', { class: 'case', for: 'confirmer-approbation' }, caseConfirm,
      h('span', null, 'J’ai relu cette révision et je souhaite créer la copie et les livrables.')),
    erreur,
    h('div', { class: 'actions actions-fin' },
      h('button', { type: 'button', class: 'bouton bouton-discret', onclick: () => { if (!state.envoi) dialogue.close(); } }, 'Annuler'),
      valider)));
  dialogue.addEventListener('close', () => {
    dialogue.remove();
    if (declencheur?.isConnected) declencheur.focus();
  });
  dialogue.addEventListener('cancel', (e) => { if (state.envoi) e.preventDefault(); });
  document.body.append(dialogue);
  dialogue.showModal();
  caseConfirm.focus();
}

/* Livrables */

const TYPES_LIVRABLE = [
  [/docx?$|word/, 'Document Word'],
  [/capella|zip$/, 'Modèle Capella (archive ZIP)'],
  [/md$|markdown/, 'Texte Markdown'],
  [/pdf$/, 'Document PDF'],
  [/json$/, 'Données JSON'],
  [/csv$/, 'Tableau CSV'],
  [/html?$/, 'Page HTML'],
  [/xlsx?$/, 'Classeur Excel'],
];

function typeLivrable(a) {
  if (a.kind === 'diagram') {
    const extension = String(a.name || '').split('.').pop().toUpperCase();
    return ['SVG', 'PNG'].includes(extension) ? `Diagramme · ${extension}` : 'Diagramme';
  }
  if (a.kind === 'capella_report') return 'Rapport de validation Capella (HTML)';
  const cle = `${a.kind || ''} ${String(a.name || '').toLowerCase()}`.toLowerCase().trim();
  const t = TYPES_LIVRABLE.find(([re]) => cle.split(/\s+/).some((mot) => re.test(mot)));
  return t ? t[1] : (a.kind ? humaniser(a.kind) : 'Fichier');
}

function urlLivrable(a) {
  const brut = a.url || a.download_url;
  if (typeof brut === 'string' && brut) {
    try {
      const u = new URL(brut, location.href);
      if (u.origin === location.origin) return u.pathname + u.search;
    } catch { /* URL invalide : on retombe sur l'identifiant */ }
  }
  if (a.id != null) return `/api/sessions/${enc(state.sessionId)}/artifacts/${enc(a.id)}`;
  return null;
}

function resultatCapella(rapport = {}) {
  if (rapport.status === 'failed') return { libelle: 'Échec du contrôle Capella', ton: 'rouge' };
  if (rapport.status !== 'validated') return { libelle: 'Pas encore vérifié', ton: 'neutre' };
  if (rapport.complete !== true || rapport.disabled_rules?.length) {
    return { libelle: 'Contrôle partiel', ton: 'ambre' };
  }
  return { libelle: 'Contrôle réussi', ton: rapport.warnings ? 'ambre' : 'vert' };
}

/* Ouverture de Capella sur l'ordinateur de l'utilisateur (version en conteneur, où Capella n'est pas installé).
   Le moteur annoncera cette possibilité par un message ou un fichier ; le nom exact du champ n'est pas encore fixé.
   Seul point d'adaptation : toute clé contenant « host » ou « hote » dans le détail Capella de l'analyse ou dans la
   configuration Capella, et tout livrable dont le type les contient. Rien n'est affiché sans information du moteur. */
function capaciteHote() {
  const docker = cfg().capabilities?.runtime === 'docker';
  return { annoncee: docker, fichiers: [], liens: [], messages: docker
    ? [cfg().capella?.message || 'Téléchargez le modèle ZIP, puis importez-le dans Capella sur votre ordinateur. L’application Docker ne lance pas Capella sur le PC hôte.'] : [] };
}

function blocHote(hote) {
  if (!hote.annoncee) return null;
  const liens = [
    ...hote.fichiers.map((a) => ({ url: urlLivrable(a), nom: String(a.name || a.id || 'Fichier d’ouverture') })),
    ...hote.liens,
  ].filter((x) => x.url);
  return h('div', { class: 'hote' },
    h('span', { class: 'hote-icone', 'aria-hidden': 'true' }, icone('ecran')),
    h('div', { class: 'hote-corps' },
      h('p', { class: 'hote-titre' }, 'Ouvrir sur votre ordinateur'),
      hote.messages.length
        ? hote.messages.map((m) => h('p', null, m))
        : h('p', null, 'L’application indique que l’ouverture dans le Capella de votre ordinateur est possible pour cette analyse.'),
      liens.length ? h('div', { class: 'actions' }, liens.map((x) =>
        h('a', { class: 'bouton bouton-secondaire', href: x.url, download: x.nom }, icone('telecharger'), `Télécharger ${x.nom}`))) : null));
}

function controleCapella(sess, archive) {
  const rapport = sess.capella || {};
  const resultat = resultatCapella(rapport);
  const config = cfg().capella || {};
  const erreurs = Array.isArray(rapport.errors) ? rapport.errors : [];
  const regles = Array.isArray(rapport.disabled_rules) ? rapport.disabled_rules : [];
  const notes = Array.isArray(rapport.notes) ? rapport.notes : [];
  const messages = [...erreurs, ...notes];
  const bilan = rapport.status ? [
    pluriel(erreurs.length, 'erreur', 'erreurs'),
    Number.isInteger(rapport.warnings) && pluriel(rapport.warnings, 'avertissement', 'avertissements'),
    rapport.project,
  ].filter(Boolean).join(' · ') : '';
  const natif = cfg().capabilities?.capella_native !== false;
  const operable = natif && archive && config.installed && config.requirements && !operationEnCours();
  const bouton = h('button', { type: 'button', class: 'bouton bouton-secondaire', disabled: !operable, 'aria-describedby': 'capella-aide',
    onclick: async () => {
      if (state.envoi || !operable) return;
      state.envoi = true;
      occuper(bouton, 'Connexion à Capella…');
      const id = sess.id;
      const jeton = navToken;
      try {
        const job = await api.capella(id, revisionDe(sess));
        if (jeton === navToken && id === state.sessionId) suivreJobSession(job.job_id, 'capella');
        else memoire.ecrire((v) => { (v.jobs ??= {})[id] = { id: job.job_id, motif: 'capella' }; });
      } catch (err) {
        if (jeton === navToken) {
          if (err.data?.error?.code === 'stale_revision') gererErreurMutation(err);
          else notifier(err.message, 'erreur');
        }
      } finally { state.envoi = false; liberer(bouton); }
    } }, rapport.status === 'validated' ? 'Ouvrir le projet dans Capella' : 'Vérifier et ouvrir dans Capella');
  const aide = !config.installed ? 'Capella n’est pas disponible dans cet environnement : la vérification automatique ne peut pas être lancée d’ici. Le ZIP s’ouvre dans votre propre Capella.'
    : !config.requirements ? 'Le module Requirements manque dans cette installation de Capella : la vérification automatique est indisponible.'
      : !archive ? 'Aucune copie du modèle n’est disponible pour cette analyse.'
        : operationEnCours() ? 'Disponible à la fin de l’opération en cours.'
          : 'Capella contrôle la copie avec ses propres règles, puis l’ouvre dans l’espace de travail dédié à cet atelier.';
  return h('section', { class: 'bloc', 'aria-labelledby': 'capella-titre' },
    h('div', { class: 'section-tete' },
      h('h2', { id: 'capella-titre', class: 'bloc-titre' }, 'Ouvrir dans Capella'),
      aideTerme('capella')),
    h('div', { class: 'preuve-tete' }, h('span', { class: `badge badge-${resultat.ton}` }, resultat.libelle),
      bilan && h('span', { class: 'preuve-message' }, bilan)),
    rapport.complete === false && h('p', { class: 'note-fournisseur note-ambre' }, icone('alerte'),
      'Certaines règles n’ont pas été évaluées. Le résultat concerne uniquement les règles exécutées.'),
    regles.length > 0 && h('details', { class: 'accordeon' }, h('summary', null, pluriel(regles.length, 'règle non évaluée', 'règles non évaluées')),
      h('ul', { class: 'liste-simple' }, regles.map((r) => h('li', null, String(r))))),
    messages.length > 0 && h('details', { class: 'accordeon' }, h('summary', null, 'Détails du contrôle'),
      h('ul', { class: 'liste-simple' }, messages.map((m) => h('li', null, String(m))))),
    blocHote(capaciteHote(sess)),
    archive && h('div', { class: 'manuel' },
      h('p', { class: 'manuel-titre' }, 'Ouvrir le ZIP dans votre Capella'),
      h('ol', { class: 'manuel-etapes' },
        h('li', null, 'Téléchargez le modèle Capella (archive ZIP) ci-dessus.'),
        h('li', null, 'Dans Capella : menu « File › Import… », puis « General › Existing Projects into Workspace ».'),
        h('li', null, 'Choisissez « Select archive file », sélectionnez le ZIP, puis « Finish ».'),
        h('li', null, 'Capella 7.0.1 ou plus récent : si « Wrong model version detected » s’affiche, clic droit sur le projet › « Migration › Migrate Project toward current version », puis ouvrez le fichier .aird.'))),
    natif && h('div', { class: 'capella-action' },
      bouton,
      h('p', { class: 'aide', id: 'capella-aide' }, aide)));
}

/* Ce que contient chaque type de fichier, en une phrase. */
const DESCRIPTIONS_LIVRABLE = {
  capella: ['Modèle Capella', 'Copie complète du projet en archive ZIP, à importer dans Capella.'],
  word: ['Spécification système', 'Document Word à lire et partager : fonctions, exigences et traçabilité.'],
  markdown: ['Texte Markdown', 'Contenu en texte brut, lisible dans tout éditeur.'],
  json: ['Données JSON', 'Données structurées, destinées à un traitement automatique.'],
  diagram: ['Diagramme', 'Image d’une vue du modèle.'],
  capella_report: ['Rapport de validation Capella', 'Résultat détaillé des règles de Capella (page HTML).'],
};

function carteLivrable(a, principal, apercu = null) {
  const url = urlLivrable(a);
  const nom = String(a.name || a.id || 'Fichier');
  const [titre, desc] = DESCRIPTIONS_LIVRABLE[a.kind] || [typeLivrable(a), null];
  const ic = a.kind === 'capella' ? 'modele' : a.kind === 'diagram' ? 'image' : 'document';
  return h('li', { class: principal ? 'livrable livrable-principal' : 'livrable' },
    h('span', { class: 'livrable-icone', 'aria-hidden': 'true' }, icone(ic)),
    h('span', { class: 'livrable-texte' },
      h('span', { class: 'livrable-nom' }, principal ? titre : nom),
      principal && desc ? h('span', { class: 'livrable-desc' }, desc) : null,
      h('span', { class: 'livrable-meta' }, [principal ? nom : typeLivrable(a), taille(a.size)].filter(Boolean).join(' · '))),
    h('span', { class: 'livrable-actions' },
      apercu,
      url
        ? h('a', { class: `bouton ${principal ? 'bouton-principal' : 'bouton-secondaire'}`, href: url, download: nom, 'aria-label': `Télécharger ${nom}` },
          icone('telecharger'), h('span', { class: 'masque-etroit' }, 'Télécharger'))
        : h('span', { class: 'muet' }, 'Lien non fourni')));
}

/* Aperçu des livrables avant téléchargement (demande d'Oscar, 04/12) : diagrammes en vignettes agrandissables,
   spécification rendue en page lisible. Rien n'est interprété comme du HTML : texte et images du même serveur. */

function libelleVue(nomFichier, m) {
  const base = String(nomFichier).replace(/\.(png|svg)$/i, '');
  if (base === 'architecture_sa') return 'Architecture SA';
  const id = /^chaine_(.+)$/.exec(base)?.[1];
  if (id) {
    const ch = (m?.chaines || []).find((c) => c && String(c.id) === id);
    return ch?.nom ? `Chaîne ${id} : ${ch.nom}` : `Chaîne ${id}`;
  }
  return base.replace(/_/g, ' ');
}

/* Une vue par nom de fichier : PNG pour l'aperçu (rendu identique partout), SVG proposé au téléchargement. */
function vuesDiagrammes(diagrammes) {
  const vues = new Map();
  diagrammes.forEach((a) => {
    const nom = String(a.name || '');
    const base = nom.replace(/\.(png|svg)$/i, '');
    const v = vues.get(base) || { base };
    if (/\.png$/i.test(nom)) v.png = a; else if (/\.svg$/i.test(nom)) v.svg = a; else v.autre = a;
    vues.set(base, v);
  });
  return [...vues.values()].sort((x, y) => (x.base !== 'architecture_sa') - (y.base !== 'architecture_sa') || x.base.localeCompare(y.base));
}

function ouvrirModaleApercu(titre, contenu, telechargements, declencheur) {
  const dialogue = h('dialog', { class: 'modale modale-large modale-apercu', 'aria-labelledby': 'apercu-titre' },
    h('div', { class: 'modale-corps' },
      h('div', { class: 'modale-tete' },
        h('h2', { id: 'apercu-titre', class: 'modale-titre' }, titre),
        h('div', { class: 'modale-outils' },
          telechargements.map(([libelle, url, nom]) => h('a', { class: 'bouton bouton-secondaire', href: url, download: nom }, icone('telecharger'), libelle)),
          h('button', { type: 'button', class: 'bouton-icone', 'aria-label': 'Fermer l’aperçu', onclick: () => dialogue.close() }, icone('fermer')))),
      h('div', { class: 'apercu-contenu' }, contenu)));
  dialogue.addEventListener('close', () => {
    dialogue.remove();
    if (declencheur?.isConnected) declencheur.focus();
  });
  document.body.append(dialogue);
  dialogue.showModal();
}

/* Vue agrandie, ajustée à la fenêtre ; un clic (ou Entrée) l'affiche en taille réelle, en SVG net, centrée sur le
   point cliqué, avec défilement (retour d'Oscar, 05/12 : l'architecture IFE, 3 200 px réduits à la largeur de la
   fenêtre, avait des noms d'échanges illisibles). Le zoom n'est proposé que s'il agrandit vraiment la vue. */
function imageZoomable(v, titre) {
  const ajustee = urlLivrable(v.png || v.svg);
  const reelle = urlLivrable(v.svg || v.png);
  const img = h('img', { class: 'apercu-image', src: ajustee, alt: titre });
  const astuce = h('p', { class: 'aide apercu-astuce', hidden: true });
  const bouton = h('button', { type: 'button', class: 'apercu-zoom', 'aria-pressed': 'false', disabled: true }, img);
  const zoome = () => bouton.getAttribute('aria-pressed') === 'true';
  const libeller = () => {
    bouton.setAttribute('aria-label', `${titre} : ${zoome() ? 'ajuster à la fenêtre' : 'afficher en taille réelle'}`);
    astuce.textContent = zoome() ? 'Faites défiler la vue ; cliquez de nouveau pour l’ajuster à la fenêtre.'
      : 'Cliquez sur la vue pour l’afficher en taille réelle.';
  };
  let largeurReelle = 0;
  const majZoomable = () => {
    const utile = zoome() || largeurReelle > img.clientWidth + 40;
    bouton.disabled = !utile;
    astuce.hidden = !utile;
  };
  const cible = new Image();
  cible.addEventListener('load', () => { largeurReelle = cible.naturalWidth; majZoomable(); });
  cible.src = reelle;
  img.addEventListener('load', majZoomable);
  libeller();
  bouton.addEventListener('click', (e) => {
    const cadre = bouton.closest('.apercu-contenu');
    const r = img.getBoundingClientRect();
    const clavier = e.detail === 0 || !r.width || !r.height;
    const fx = clavier ? 0.5 : Math.min(Math.max((e.clientX - r.left) / r.width, 0), 1);
    const fy = clavier ? 0.5 : Math.min(Math.max((e.clientY - r.top) / r.height, 0), 1);
    bouton.setAttribute('aria-pressed', String(!zoome()));
    bouton.classList.toggle('apercu-zoom-reel', zoome());
    libeller();
    const centrer = () => {
      if (!cadre) return;
      const ri = img.getBoundingClientRect();
      const rc = cadre.getBoundingClientRect();
      cadre.scrollLeft += ri.left - rc.left + fx * ri.width - rc.width / 2;
      cadre.scrollTop += ri.top - rc.top + fy * ri.height - rc.height / 2;
    };
    const src = zoome() ? reelle : ajustee;
    if (img.getAttribute('src') !== src) {
      img.addEventListener('load', () => requestAnimationFrame(centrer), { once: true });
      img.src = src;
    } else requestAnimationFrame(centrer);
  });
  return h('div', { class: 'apercu-vue' }, astuce, bouton);
}

function blocApercuDiagrammes(diagrammes, sess) {
  const m = modele(sess);
  const vues = vuesDiagrammes(diagrammes);
  return h('ul', { class: 'vignettes', role: 'list' }, vues.map((v) => {
    const image = v.png || v.svg;
    const titre = libelleVue(v.base, m);
    const liens = [v.png && ['PNG', urlLivrable(v.png), v.png.name], v.svg && ['SVG', urlLivrable(v.svg), v.svg.name]].filter((l) => l && l[1]);
    const agrandir = image && urlLivrable(image)
      ? h('button', { type: 'button', class: 'vignette-image', 'aria-label': `Agrandir : ${titre}`,
        onclick: (e) => ouvrirModaleApercu(titre, imageZoomable(v, titre), liens, e.currentTarget) },
        h('img', { src: urlLivrable(image), alt: '', loading: 'lazy' }))
      : h('span', { class: 'vignette-image vignette-vide' }, icone('image'));
    return h('li', { class: 'vignette' },
      agrandir,
      h('p', { class: 'vignette-titre' }, titre),
      h('p', { class: 'vignette-liens' }, liens.length
        ? liens.map(([libelle, url, nom]) => h('a', { class: 'lien-texte', href: url, download: nom, 'aria-label': `Télécharger ${titre} en ${libelle}` }, icone('telecharger'), libelle))
        : h('span', { class: 'muet' }, 'Lien non fourni')));
  }));
}

/* Texte avec « **gras** », sans jamais passer par innerHTML. */
function enligne(texte) {
  return String(texte).split(/(\*\*[^*]+\*\*)/).filter(Boolean)
    .map((morceau) => /^\*\*[^*]+\*\*$/.test(morceau) ? h('strong', null, morceau.slice(2, -2)) : morceau);
}

/* Rendu de specification.md, écrit par sf5.documentaire.markdown : titres, paragraphes, notes en italique,
   citations, puces, tableaux et images des vues (rattachées aux livrables par leur nom de fichier). */
function rendreSpecification(texte, diagrammes) {
  const parNom = new Map(diagrammes.map((a) => [String(a.name || ''), a]));
  const lignes = String(texte).replace(/\r\n?/g, '\n').split('\n');
  const blocs = [];
  let i = 0;
  while (i < lignes.length) {
    const l = lignes[i];
    if (!l.trim()) { i += 1; continue; }
    const titre = /^(#{1,4})\s+(.*)$/.exec(l);
    if (titre) {
      blocs.push(h(`h${Math.min(titre[1].length + 2, 6)}`, { class: `spec-titre spec-titre-${titre[1].length}` }, enligne(titre[2])));
      i += 1;
    } else if (l.startsWith('|')) {
      const rangees = [];
      while (i < lignes.length && lignes[i].startsWith('|')) { rangees.push(lignes[i]); i += 1; }
      const cellules = (r) => r.replace(/^\|\s?/, '').replace(/\s?\|$/, '').split(' | ');
      const corps = rangees.slice(2).map(cellules);
      blocs.push(h('div', { class: 'spec-tableau' }, h('table', null,
        h('thead', null, h('tr', null, cellules(rangees[0]).map((c) => h('th', { scope: 'col' }, enligne(c))))),
        h('tbody', null, corps.map((r) => h('tr', null, r.map((c) => h('td', null, enligne(c)))))))));
    } else if (l.startsWith('- ')) {
      const puces = [];
      while (i < lignes.length && lignes[i].startsWith('- ')) { puces.push(lignes[i].slice(2)); i += 1; }
      blocs.push(h('ul', { class: 'spec-puces' }, puces.map((p) => h('li', null, enligne(p)))));
    } else if (l.startsWith('> ')) {
      blocs.push(h('blockquote', { class: 'spec-citation' }, enligne(l.slice(2))));
      i += 1;
    } else if (/^!\[[^\]]*\]\([^)]*\)$/.test(l)) {
      const [, legende, chemin] = /^!\[([^\]]*)\]\(([^)]*)\)$/.exec(l);
      const nom = chemin.split('/').pop();
      const a = parNom.get(nom.replace(/\.svg$/i, '.png')) || parNom.get(nom);
      const url = a && urlLivrable(a);
      if (url) blocs.push(h('figure', { class: 'spec-figure' }, h('img', { src: url, alt: legende, loading: 'lazy' })));
      i += 1;
    } else if (/^\*[^*].*\*$/.test(l)) {
      blocs.push(h('p', { class: 'spec-note' }, l.slice(1, -1)));
      i += 1;
    } else {
      blocs.push(h('p', null, enligne(l)));
      i += 1;
    }
  }
  return h('article', { class: 'spec-apercu' }, blocs);
}

async function ouvrirApercuSpecification(md, word, diagrammes, declencheur) {
  const url = urlLivrable(md);
  if (!url) return;
  occuper(declencheur, 'Ouverture…');
  let texte;
  try {
    const rep = await fetch(url, { credentials: 'same-origin' });
    if (!rep.ok) throw new Error(String(rep.status));
    texte = await rep.text();
  } catch {
    liberer(declencheur);
    notifier('Aperçu indisponible : téléchargez le document Word.', 'erreur');
    return;
  }
  liberer(declencheur);
  const liens = [word && urlLivrable(word) && ['Word', urlLivrable(word), word.name], ['Markdown', url, md.name]].filter(Boolean);
  ouvrirModaleApercu('Aperçu de la spécification', rendreSpecification(texte, diagrammes), liens, declencheur);
}

function ongletLivrables() {
  const sess = state.session;
  const k = cleStatut(sess);
  const liste = artefacts(sess);
  const blocs = [];
  const hote = capaciteHote(sess);

  if (!liste.length) {
    blocs.push(etatSimple(
      k === 'revue' ? 'Les fichiers seront créés après votre accord' : (operationEnCours() ? 'Création en cours' : 'Aucun fichier disponible'),
      k === 'revue' ? 'Relisez la proposition, puis approuvez-la pour créer la copie du modèle Capella et la spécification.' : (operationEnCours() ? 'Les fichiers apparaîtront ici à la fin du calcul.' : 'L’application n’a transmis aucun fichier pour cette analyse.'),
      k === 'revue' ? h('button', { type: 'button', class: 'bouton bouton-secondaire', onclick: () => changerOnglet('proposition', true) }, 'Relire la proposition') : null));
  } else {
    const restants = liste.filter((a) => !hote.fichiers.includes(a));
    const ordre = { capella: 0, word: 1, markdown: 2 };
    const principaux = restants.filter((a) => a.kind in ordre).sort((x, y) => ordre[x.kind] - ordre[y.kind]);
    const diagrammes = restants.filter((a) => a.kind === 'diagram');
    const techniques = restants.filter((a) => !(a.kind in ordre) && a.kind !== 'diagram');
    blocs.push(h('section', { class: 'bloc', 'aria-labelledby': 'fichiers-titre' },
      h('div', { class: 'section-tete' },
        h('h2', { id: 'fichiers-titre', class: 'bloc-titre' }, 'Vos fichiers'),
        aideTerme('copie')),
      h('p', { class: 'muet' }, 'Créés à partir de la version que vous avez approuvée.'),
      !restants.some((a) => a.kind === 'word') && h('p', { class: 'alerte-douce', role: 'status' },
        'Le document Word n’a pas été produit. Téléchargez le Markdown s’il est disponible et consultez le journal pour connaître la cause.'),
      principaux.length
        ? h('ul', { class: 'livrables livrables-principaux', role: 'list' }, principaux.map((a) => {
          const md = a.kind === 'word' && liste.find((x) => x.kind === 'markdown' && /^specification\.md$/i.test(String(x.name || '')));
          const apercu = md && urlLivrable(md)
            ? h('button', { type: 'button', class: 'bouton bouton-secondaire', 'aria-label': 'Aperçu de la spécification',
              onclick: (e) => ouvrirApercuSpecification(md, a, diagrammes, e.currentTarget) }, icone('apercu'), h('span', { class: 'masque-etroit' }, 'Aperçu'))
            : null;
          return carteLivrable(a, true, apercu);
        }))
        : h('p', { class: 'alerte-douce' }, icone('alerte'), 'Ni le modèle Capella ni la spécification Word ne figurent parmi les fichiers transmis.'),
      diagrammes.length ? h('section', { class: 'diagrammes-apercu', 'aria-labelledby': 'diagrammes-titre' },
        h('h3', { id: 'diagrammes-titre', class: 'titre-section' }, 'Diagrammes', h('span', { class: 'compte' }, String(vuesDiagrammes(diagrammes).length))),
        h('p', { class: 'aide' }, 'Vues du modèle reprises dans la spécification. Cliquez sur une vue pour l’agrandir.'),
        blocApercuDiagrammes(diagrammes, sess)) : null,
      techniques.length ? h('details', { class: 'accordeon' },
        h('summary', null, 'Fichiers avancés', h('span', { class: 'compte' }, String(techniques.length))),
        h('p', { class: 'aide' }, 'Données structurées et fichiers de contrôle pour un traitement automatique.'),
        h('ul', { class: 'livrables', role: 'list' }, techniques.map((a) => carteLivrable(a, false)))) : null));
  }

  if (liste.length || k === 'termine' || k === 'incomplet') {
    const archive = liste.some((a) => a.kind === 'capella');
    const relecture = (sess.view?.journal || []).findLast((ligne) =>
      typeof ligne === 'string' && /^SF5 : copie Capella .*relecture (OK|KO)$/.test(ligne));
    blocs.push(controleCapella(sess, archive));
    if (relecture) blocs.push(h('p', { class: 'aide relecture-copie' }, `Relecture automatique de la copie : ${relecture.slice(6)}`));
  }
  if (sess.revised_from && (k === 'termine' || k === 'incomplet')) {
    blocs.push(h('p', { class: 'aide' }, 'Modification de ', h('a', { href: `#/analyse/${enc(sess.revised_from)}/livrables` }, 'l’analyse d’origine'),
      sess.change_request ? ` : « ${tronque(String(sess.change_request), 160)} »` : '', '. Ses fichiers restent disponibles.'));
  }
  const modifier = blocModifier(sess);   // juste sous les fichiers : c'est d'eux que part la demande
  if (modifier) blocs.splice(liste.length ? 1 : blocs.length, 0, modifier);
  return h('div', { class: 'livrables-onglet' }, blocs);
}

/* Modèle (vue secondaire) */

function grouperParAllocation(fonctions, idx) {
  const groupes = new Map();
  fonctions.forEach((f) => {
    const cle = f.allouee_a != null && f.allouee_a !== '' ? String(f.allouee_a) : '';
    if (!groupes.has(cle)) groupes.set(cle, []);
    groupes.get(cle).push(f);
  });
  return [...groupes.entries()]
    .sort((a, b) => (a[0] === '') - (b[0] === ''))
    .map(([cle, fs]) => ({ cle, nom: cle ? idx.nom(cle) : 'Non allouées', fonctions: fs }));
}

function perimetreSchema(m, idx, selection) {
  const toutes = (m.fonctions || []).filter((f) => f && f.id != null);
  if (toutes.length <= SEUIL_SCHEMA) return { fonctions: toutes, portee: 'tout' };
  if (selection) {
    const liees = new Set(idx.fctParExigence.get(selection) || []);
    const set = new Set(liees);
    (m.echanges || []).forEach((x) => {
      if (liees.has(String(x.source_fct))) set.add(String(x.cible_fct));
      if (liees.has(String(x.cible_fct))) set.add(String(x.source_fct));
    });
    if (set.size && set.size <= SEUIL_SCHEMA) return { fonctions: toutes.filter((f) => set.has(String(f.id))), portee: 'exigence' };
  }
  return null;
}

function couper(t, max, nbLignes) {
  const mots = String(t).split(/\s+/).filter(Boolean);
  const lignes = [];
  let cur = '';
  mots.forEach((m) => {
    if (!cur) cur = m;
    else if (`${cur} ${m}`.length <= max) cur += ` ${m}`;
    else { lignes.push(cur); cur = m; }
  });
  if (cur) lignes.push(cur);
  if (lignes.length > nbLignes) {
    const res = lignes.slice(0, nbLignes - 1);
    res.push(tronque(lignes.slice(nbLignes - 1).join(' '), max));
    return res.map((l) => tronque(l, max));
  }
  return lignes.map((l) => tronque(l, max));
}

function schema(fonctions, m, idx, surbrillance) {
  const W = 196, H = 62, GX = 150, GY = 28, P = 24, T = 34;
  const colonnes = grouperParAllocation(fonctions, idx);
  const pos = new Map();
  colonnes.forEach((col, ci) => col.fonctions.forEach((f, ri) => pos.set(String(f.id), { x: P + ci * (W + GX), y: P + T + ri * (H + GY), c: ci })));
  const largeur = P * 2 + colonnes.length * W + (colonnes.length - 1) * GX + 60;
  const hauteur = P * 2 + T + Math.max(...colonnes.map((c) => c.fonctions.length)) * (H + GY) - GY;

  const aretes = s('g', { class: 'aretes' });
  const etiquettes = s('g', { class: 'etiquettes' });
  const paires = new Map();
  let nbAretes = 0;
  (m.echanges || []).forEach((x) => {
    const a = pos.get(String(x?.source_fct)), b = pos.get(String(x?.cible_fct));
    if (!a || !b) return;
    nbAretes += 1;
    const cle = `${x.source_fct}>${x.cible_fct}`;
    const n = paires.get(cle) || 0;
    paires.set(cle, n + 1);
    const dec = n * 10;
    let p0, p1, p2, p3;
    if (a.c < b.c) {
      p0 = [a.x + W, a.y + H / 2 + dec]; p3 = [b.x, b.y + H / 2 + dec];
      const d = (p3[0] - p0[0]) / 2; p1 = [p0[0] + d, p0[1]]; p2 = [p3[0] - d, p3[1]];
    } else if (a.c > b.c) {
      p0 = [a.x, a.y + H / 2 + dec]; p3 = [b.x + W, b.y + H / 2 + dec];
      const d = (p0[0] - p3[0]) / 2; p1 = [p0[0] - d, p0[1]]; p2 = [p3[0] + d, p3[1]];
    } else {
      const bombe = 44 + n * 14;
      p0 = [a.x + W, a.y + H / 2 - 8]; p3 = [b.x + W, b.y + H / 2 + 8];
      p1 = [p0[0] + bombe, p0[1]]; p2 = [p3[0] + bombe, p3[1]];
    }
    const lie = surbrillance.has(String(x.source_fct)) || surbrillance.has(String(x.cible_fct));
    aretes.append(s('path', { d: `M${p0} C${p1} ${p2} ${p3}`, class: lie ? 'arete arete-liee' : 'arete', 'marker-end': 'url(#fleche)' }));
    const nom = String(x.nom || '');
    if (nom) {
      const mx = (p0[0] + 3 * p1[0] + 3 * p2[0] + p3[0]) / 8;
      const my = (p0[1] + 3 * p1[1] + 3 * p2[1] + p3[1]) / 8;
      const court = tronque(nom, 22);
      const lw = court.length * 6.2 + 12;
      etiquettes.append(s('g', null,
        s('title', { text: nom }),
        s('rect', { x: mx - lw / 2, y: my - 9, width: lw, height: 18, rx: 4, class: 'etiquette-fond' }),
        s('text', { x: mx, y: my + 4, 'text-anchor': 'middle', class: 'etiquette-texte', text: court })));
    }
  });

  const entetes = colonnes.map((col, ci) => s('text', { x: P + ci * (W + GX) + W / 2, y: P + 12, 'text-anchor': 'middle', class: 'colonne-titre', text: tronque(col.nom, 28) }));
  const noeuds = fonctions.map((f) => {
    const id = String(f.id);
    const p = pos.get(id);
    const lignes = couper(f.nom || id, 26, 2);
    const parent = f.parent != null && f.parent !== '' ? `dans ${tronque(idx.nom(f.parent), 24)}` : null;
    return s('g', { class: surbrillance.has(id) ? 'noeud noeud-lie' : 'noeud' },
      s('title', { text: [f.nom || id, parent].filter(Boolean).join(' — ') }),
      s('rect', { x: p.x, y: p.y, width: W, height: H, rx: 8 }),
      lignes.map((l, i) => s('text', { x: p.x + 12, y: p.y + 22 + i * 16, class: 'noeud-nom', text: l })),
      parent && s('text', { x: p.x + 12, y: p.y + H - 9, class: 'noeud-parent', text: parent }));
  });

  const svg = s('svg', { class: 'schema', viewBox: `0 0 ${largeur} ${hauteur}`, width: largeur, height: hauteur, role: 'img', 'aria-label': `Schéma de ${pluriel(fonctions.length, 'fonction', 'fonctions')} réparties par acteur, reliées par ${pluriel(nbAretes, 'échange', 'échanges')}.` },
    s('defs', null, s('marker', { id: 'fleche', viewBox: '0 0 10 10', refX: 9, refY: 5, markerWidth: 7, markerHeight: 7, orient: 'auto-start-reverse' },
      s('path', { d: 'M0 0L10 5L0 10z', class: 'fleche' }))),
    entetes, aretes, noeuds, etiquettes);
  return svg;
}

function listeModele(m, idx, surbrillance) {
  const fonctions = (m.fonctions || []).filter((f) => f && f.id != null);
  const echanges = (m.echanges || []).filter(Boolean);
  const chaines = (m.chaines || []).filter(Boolean);
  return h('div', { class: 'modele-liste' },
    h('section', null,
      h('h3', { class: 'titre-section' }, 'Fonctions par acteur'),
      grouperParAllocation(fonctions, idx).map((g) => h('div', { class: 'groupe' },
        h('h4', { class: 'groupe-titre' }, g.nom, h('span', { class: 'compte' }, String(g.fonctions.length))),
        h('ul', { class: 'groupe-liste', role: 'list' }, g.fonctions.map((f) => {
          const id = String(f.id);
          const exs = (idx.exigencesParFct.get(id) || []).map((e) => idx.nom(e));
          return h('li', { class: surbrillance.has(id) ? 'groupe-item groupe-item-lie' : 'groupe-item' },
            h('p', { class: 'fonction-nom' }, String(f.nom || id), surbrillance.has(id) ? h('span', { class: 'marque-petrole' }, ' · exigence sélectionnée') : null),
            h('p', { class: 'fonction-meta' }, [f.parent ? `sous-fonction de ${idx.nom(f.parent)}` : null, exs.length ? `répond à : ${exs.join(', ')}` : 'aucune exigence liée'].filter(Boolean).join(' · ')));
        }))))),
    echanges.length ? h('section', null,
      h('h3', { class: 'titre-section' }, 'Échanges'),
      h('div', { class: 'table-defilement' }, h('table', { class: 'table' },
        h('thead', null, h('tr', null, h('th', { scope: 'col' }, 'De'), h('th', { scope: 'col' }, 'Échange'), h('th', { scope: 'col' }, 'Vers'))),
        h('tbody', null, echanges.map((x) => h('tr', null,
          h('td', null, idx.nom(x.source_fct)),
          h('td', { class: 'table-fort' }, String(x.nom || 'sans nom')),
          h('td', null, idx.nom(x.cible_fct)))))))) : null,
    chaines.length ? h('section', null,
      h('h3', { class: 'titre-section' }, 'Chaînes fonctionnelles'),
      h('ul', { class: 'capacites', role: 'list' }, chaines.map((c) => h('li', null,
        h('p', { class: 'fonction-nom' }, String(c.nom || c.id)),
        h('p', { class: 'fonction-meta' }, idsDe(c.fonctions).map((f) => idx.nom(f)).join(' → ')))))) : null);
}

function ouvrirModele() {
  const m = modele(state.session);
  if (!m) return;
  const idx = state.analyse.idx || indexer(m);
  const selection = state.analyse.selection;
  const surbrillance = new Set(selection ? (idx.fctParExigence.get(selection) || []) : []);
  const perimetre = perimetreSchema(m, idx, selection);
  const nbF = (m.fonctions || []).length, nbE = (m.echanges || []).length;
  let mode = perimetre ? 'schema' : 'liste';
  const corps = h('div', { class: 'modele-corps' });
  const boutons = {};
  const legende = selection && surbrillance.size ? `Les fonctions liées à « ${idx.nom(selection)} » sont mises en évidence.` : null;

  const afficher = () => {
    Object.entries(boutons).forEach(([k, b]) => b.setAttribute('aria-pressed', String(k === mode)));
    if (mode === 'schema' && perimetre) {
      remplacer(corps,
        perimetre.portee === 'exigence' && h('p', { class: 'muet' }, `Le modèle compte ${nbF} fonctions : le schéma se limite à celles de l’exigence sélectionnée et à leurs voisines directes.`),
        legende && h('p', { class: 'legende-schema' }, h('span', { class: 'pastille', 'aria-hidden': 'true' }), legende),
        h('div', { class: 'schema-defilement', tabindex: '0', 'aria-label': 'Schéma du modèle, défilable' }, schema(perimetre.fonctions, m, idx, surbrillance)));
    } else {
      remplacer(corps,
        !perimetre && h('p', { class: 'muet' }, `Au-delà de ${SEUIL_SCHEMA} fonctions, le modèle est présenté sous forme de liste groupée pour rester lisible. Sélectionnez une exigence pour voir son schéma local.`),
        listeModele(m, idx, surbrillance));
    }
  };

  const bascule = perimetre ? h('div', { class: 'segment', role: 'group', 'aria-label': 'Présentation' },
    ['schema', 'liste'].map((k) => {
      boutons[k] = h('button', { type: 'button', class: 'segment-bouton', onclick: () => { mode = k; afficher(); } }, k === 'schema' ? 'Schéma' : 'Liste');
      return boutons[k];
    })) : null;

  const dialogue = h('dialog', { class: 'modale modale-large', 'aria-labelledby': 'modele-titre' },
    h('div', { class: 'modale-corps' },
      h('div', { class: 'modale-tete' },
        h('div', null,
          h('h2', { id: 'modele-titre', class: 'modale-titre' }, 'Modèle fonctionnel proposé'),
          h('p', { class: 'muet' }, `Lecture seule · ${pluriel(nbF, 'fonction', 'fonctions')} · ${pluriel(nbE, 'échange', 'échanges')}`)),
        h('div', { class: 'modale-outils' }, bascule,
          h('button', { type: 'button', class: 'bouton-icone', 'aria-label': 'Fermer', onclick: () => { if (!state.envoi) dialogue.close(); } }, icone('fermer')))),
      corps));
  dialogue.addEventListener('close', () => dialogue.remove());
  document.body.append(dialogue);
  afficher();
  dialogue.showModal();
}

/* ---------- Réglages ---------- */

async function vueReglages() {
  titreDocument('Réglages');
  const jeton = navToken;
  const corps = h('div', { class: 'reglages' }, chargement('Chargement des réglages…'));
  vue.append(
    h('header', { class: 'page-tete page-tete-simple' },
      h('div', { class: 'page-tete-texte' },
        h('h1', { class: 'titre-page' }, 'Réglages'),
        h('p', { class: 'sous-titre' }, cfg().settings_locked ? 'L’IA de ce serveur est fixée par son administrateur ; les exemples enregistrés restent disponibles sans clé.' : 'Trois étapes : choisissez un fournisseur d’IA, collez sa clé, testez puis enregistrez. Vous pouvez changer de clé à tout moment.'))),
    corps);
  focusTitre();
  let sessions = [];
  try {
    await chargerConfig();
    sessions = listeSessions(await api.sessions().catch(() => []));
  } catch (e) {
    if (jeton !== navToken) return;
    corps.replaceChildren(blocErreur(e.message, () => render()));
    return;
  }
  if (jeton !== navToken) return;
  const calcul = sessions.some((x) => cleStatut(x) === 'calcul');
  // Repeint après enregistrement ou retrait de clé, sans quitter la page.
  const peindre = (choisi) => {
    if (jeton !== navToken) return;
    corps.replaceChildren(cfg().settings_locked ? sectionIAImposee() : sectionIA(calcul, peindre, choisi), sectionCapella(), sectionExemple(), sectionAPropos());
  };
  peindre(null);
}

/* Résultats de test réussis, en mémoire de la page seulement (jamais de clé). */
const testsIA = new Map();

function signatureIA(id, modele, url) {
  return JSON.stringify([String(id), String(modele || ''), String(url || '')]);
}

function signatureEnregistree(p) {
  return signatureIA(p.id, p.model, p.custom_url ? p.base_url : '');
}

function connexionTestee(p) {
  return !!p && p.configured !== false && testsIA.get(String(p.id)) === signatureEnregistree(p);
}

function besoinCle(p) {
  return !!p && !estExemple(p) && !p.local;
}

function urlExterne(v) {
  try {
    const u = new URL(String(v ?? ''));
    return u.protocol === 'https:' || u.protocol === 'http:' ? u.href : null;
  } catch { return null; }
}

function dureeReponse(ms) {
  const n = Number(ms);
  if (ms == null || !Number.isFinite(n) || n < 0) return '';
  return n < 1000 ? `${Math.round(n)} ms` : `${(n / 1000).toFixed(1).replace('.', ',')} s`;
}

function etatCle(p) {
  if (estExemple(p)) return { libelle: 'Sans IA', ton: 'neutre' };
  if (p.local) return p.configured === false ? { libelle: 'À vérifier', ton: 'ambre' } : { libelle: 'Sans clé', ton: 'neutre' };
  return p.configured === false ? { libelle: 'Clé à saisir', ton: 'ambre' } : { libelle: 'Clé enregistrée', ton: 'vert' };
}

function enteteEtapeReglage(n, titre) {
  return h('h3', { class: 'reglage-etape' }, h('span', { class: 'reglage-etape-num', 'aria-hidden': 'true' }, String(n)), titre);
}

const GROUPES_IA = [
  ['Services en ligne', (p) => !estExemple(p) && !p.local && !p.custom_url],
  ['Sur cet ordinateur', (p) => !estExemple(p) && !!p.local],
  ['Avancé', (p) => !estExemple(p) && !p.local && !!p.custom_url],
  ['Sans IA', (p) => estExemple(p)],
];

function sectionIA(calcul, peindre, choisiInitial) {
  const liste = fournisseurs();
  const jeton = navToken;
  let choisi = fournisseur(choisiInitial)?.id ?? fournisseur(fournisseurActuel())?.id ?? liste[0]?.id ?? null;
  let occupe = false;
  let dernierTest = null; // { sig, avecCle } du dernier test réussi sur les valeurs affichées
  let champCle = null, champModele = null, champUrl = null;

  const resume = h('div', { class: 'ia-active' });
  const details = h('div', { class: 'ia-details' });
  const resultat = h('div', { class: 'ia-resultat', role: 'status', 'aria-live': 'polite' });
  const aideTest = h('p', { class: 'aide', id: 'test-aide' });
  const etat = h('p', { class: 'aide-envoi', role: 'status', 'aria-live': 'polite' });
  const tester = h('button', { type: 'button', class: 'bouton bouton-secondaire', 'aria-describedby': 'test-aide', onclick: () => lancerTest() }, 'Tester la connexion');
  const enregistrer = h('button', { type: 'submit', class: 'bouton bouton-principal' }, 'Enregistrer');
  const zoneTest = h('div', { class: 'ia-test' }, enteteEtapeReglage(3, 'Testez, puis enregistrez'), h('div', { class: 'ia-test-ligne' }, tester, aideTest), resultat);
  // Un champ à corriger peut se trouver dans les options repliées : on les déplie avant d'y placer le focus.
  const focaliser = (el) => {
    const repli = el?.closest('details');
    if (repli) repli.open = true;
    el?.focus();
  };

  /* État actif, tel qu'enregistré par l'application. */
  const majResume = () => {
    const a = fournisseur(fournisseurActuel());
    if (!a) {
      remplacer(resume, h('p', { class: 'surtitre' }, 'Nouvelles analyses'), h('p', { class: 'ia-active-nom' }, 'Aucune IA choisie'));
      return;
    }
    const ec = etatCle(a);
    const teste = connexionTestee(a);
    remplacer(resume,
      h('p', { class: 'surtitre' }, 'Utilisée pour les nouvelles analyses'),
      h('div', { class: 'ia-active-ligne' },
        h('p', { class: 'ia-active-nom' }, libelleFournisseur(a)),
        h('span', { class: `badge badge-${ec.ton}` }, ec.libelle),
        !estExemple(a) && h('span', { class: `badge badge-${teste ? 'vert' : 'neutre'}` }, teste ? 'Connexion testée' : 'Connexion non testée')),
      h('p', { class: 'muet' }, estExemple(a)
        ? 'Le mode exemple rejoue une analyse enregistrée : il ne traite pas vos contenus. Choisissez une IA ci-dessous pour analyser vos propres données.'
        : [a.model ? `Modèle ${a.model}` : null, a.local ? 'traitement sur cet ordinateur' : 'service en ligne'].filter(Boolean).join(' · ')));
  };

  const ecrireEtat = (message, bloque = false) => {
    etat.textContent = message || '';
    etat.classList.toggle('aide-envoi-bloque', !!bloque);
  };

  const afficherResultat = (ok, titre, ...lignes) => {
    delete resultat.dataset.perime;
    remplacer(resultat, h('div', { class: `ia-resultat-bloc ${ok ? 'ia-resultat-ok' : 'ia-resultat-echec'}` },
      icone(ok ? 'check' : 'alerte'),
      h('div', null, h('p', { class: 'ia-resultat-titre' }, titre), lignes.filter(Boolean).map((l) => h('p', null, l)))));
  };

  /* Toute modification rend caduc le résultat de test affiché. */
  const invalider = () => {
    // Annoncé une seule fois, pas à chaque frappe.
    if (resultat.childNodes.length && resultat.dataset.perime !== '1') {
      remplacer(resultat, h('p', { class: 'muet' }, 'Les valeurs ont changé depuis le dernier test : testez à nouveau si besoin.'));
      resultat.dataset.perime = '1';
    }
    dernierTest = null;
    if (etat.textContent) ecrireEtat('');
  };

  const majBoutons = () => {
    const p = fournisseur(choisi);
    const bloque = occupe || calcul;
    zoneTest.hidden = !p || estExemple(p);
    if (tester.getAttribute('aria-busy') !== 'true') tester.disabled = bloque || !p;
    if (enregistrer.getAttribute('aria-busy') !== 'true') enregistrer.disabled = bloque || !p;
    champs.disabled = bloque;
  };

  const bloquer = (on) => {
    occupe = on;
    majBoutons();
  };

  const confirmerRetrait = (p, declencheur) => {
    if (occupe || state.envoi) return;
    const erreur = h('p', { class: 'erreur-formulaire', role: 'alert', hidden: true });
    const confirmer = h('button', { type: 'submit', class: 'bouton bouton-danger' }, 'Retirer la clé');
    const annuler = h('button', { type: 'button', class: 'bouton bouton-discret', onclick: () => { if (!state.envoi) dialogue.close(); } }, 'Annuler');
    const dialogue = h('dialog', { class: 'modale', 'aria-labelledby': 'retrait-titre', 'aria-describedby': 'retrait-texte' },
      h('form', { class: 'modale-corps', novalidate: true, onsubmit: async (e) => {
        e.preventDefault();
        if (state.envoi) return;
        state.envoi = true;
        bloquer(true);
        annuler.disabled = true;
        erreur.hidden = true;
        occuper(confirmer, 'Retrait…');
        try {
          await api.enregistrerConfig({ provider: p.id, remove_key: true });
          testsIA.clear();
          await chargerConfig();
          state.envoi = false;
          dialogue.close();
          if (jeton !== navToken) return;
          notifier(`Clé retirée pour ${libelleFournisseur(p)}.`, 'succes');
          peindre(p.id);
          document.getElementById('fournisseur-ia')?.focus();
        } catch (err) {
          if (jeton !== navToken) return;
          erreur.textContent = err.message;
          erreur.hidden = false;
          liberer(confirmer);
          annuler.disabled = false;
        } finally {
          state.envoi = false;
          if (jeton === navToken) bloquer(false);
        }
      } },
      h('div', { class: 'modale-tete' },
        h('h2', { id: 'retrait-titre', class: 'modale-titre' }, 'Retirer la clé ?'),
        h('button', { type: 'button', class: 'bouton-icone', 'aria-label': 'Fermer', onclick: () => { if (!state.envoi) dialogue.close(); } }, icone('fermer'))),
      h('p', { id: 'retrait-texte' }, `La clé enregistrée pour ${libelleFournisseur(p)} sera effacée de cet ordinateur. Pour utiliser de nouveau ce fournisseur, il faudra ressaisir une clé.`),
      erreur,
      h('div', { class: 'actions actions-fin' }, annuler, confirmer)));
    dialogue.addEventListener('cancel', (e) => { if (state.envoi) e.preventDefault(); });
    dialogue.addEventListener('close', () => {
      dialogue.remove();
      if (declencheur?.isConnected) declencheur.focus();
    });
    document.body.append(dialogue);
    dialogue.showModal();
    annuler.focus();
  };

  /* Champs propres au fournisseur choisi, préremplis avec ses valeurs enregistrées. */
  const majDetails = () => {
    const p = fournisseur(choisi);
    champCle = champModele = champUrl = null;
    dernierTest = null;
    delete resultat.dataset.perime;
    resultat.replaceChildren();
    ecrireEtat('');
    if (!p) {
      remplacer(details, h('p', { class: 'muet' }, 'Aucun fournisseur n’est déclaré par l’application.'));
      majBoutons();
      return;
    }
    const ec = etatCle(p);
    const blocs = [h('div', { class: 'ia-choisi' },
      h('div', { class: 'ia-choisi-texte' },
        p.description ? h('p', null, String(p.description)) : null,
        h('p', { class: 'muet' }, estExemple(p) ? 'Aucun appel à une IA : rejoue une analyse enregistrée, sans traiter vos contenus.'
          : p.local ? 'Les consignes et vos contenus restent sur cet ordinateur.'
            : `À chaque calcul, la consigne et le contenu fourni sont envoyés à ${libelleFournisseur(p)}.`)),
      h('span', { class: `badge badge-${ec.ton}` }, ec.libelle))];

    if (besoinCle(p)) {
      const enregistree = p.configured !== false;
      const lienCle = urlExterne(p.console_url);
      champCle = h('input', { id: 'cle-api', class: 'champ', type: 'password', autocomplete: 'off', spellcheck: 'false', autocapitalize: 'off', 'aria-describedby': 'cle-aide',
        placeholder: enregistree ? 'Clé enregistrée : laisser vide pour la garder' : 'Collez votre clé', oninput: invalider });
      const voir = h('button', { type: 'button', class: 'bouton bouton-secondaire bouton-compact', 'aria-pressed': 'false', 'aria-controls': 'cle-api', onclick: () => {
        const montrer = champCle.type === 'password';
        champCle.type = montrer ? 'text' : 'password';
        voir.setAttribute('aria-pressed', String(montrer));
        voir.textContent = montrer ? 'Masquer' : 'Afficher';
      } }, 'Afficher');
      const retirer = enregistree ? h('button', { type: 'button', class: 'bouton bouton-discret bouton-discret-danger', onclick: () => confirmerRetrait(p, retirer) }, 'Retirer la clé') : null;
      blocs.push(
        enteteEtapeReglage(2, enregistree ? 'Clé d’API enregistrée' : 'Collez la clé d’API'),
        h('div', { class: 'ia-champ-tete' },
          h('label', { class: 'etiquette', for: 'cle-api' }, enregistree ? 'Nouvelle clé d’API ' : 'Clé d’API', enregistree ? h('span', { class: 'facultatif' }, '(pour remplacer la clé actuelle)') : null),
          lienCle && h('a', { class: 'lien-externe', href: lienCle, target: '_blank', rel: 'noopener noreferrer' },
            'Créer ou obtenir une clé', h('span', { class: 'visuellement-cache' }, ' (ouvre le site du fournisseur)'))),
        h('div', { class: 'champ-groupe' }, champCle, voir),
        h('p', { class: 'aide', id: 'cle-aide' }, enregistree
          ? 'Une clé est enregistrée sur cet ordinateur ; elle n’est jamais réaffichée. Collez une nouvelle clé pour la remplacer.'
          : 'La clé est conservée par l’application sur cet ordinateur, jamais dans le navigateur.'),
        retirer);
    }

    // Modèle et adresse : repliés par défaut, mais toujours modifiables (dépliés si l'adresse manque).
    const avance = [];
    if (!estExemple(p)) {
      champModele = h('input', { id: 'modele-ia', class: 'champ', type: 'text', value: p.model ? String(p.model) : '', autocomplete: 'off', spellcheck: 'false', autocapitalize: 'off', 'aria-describedby': 'modele-aide', oninput: invalider });
      avance.push(
        h('label', { class: 'etiquette', for: 'modele-ia' }, 'Modèle'),
        champModele,
        h('p', { class: 'aide', id: 'modele-aide' }, p.local
          ? 'Nom exact d’un modèle disponible sur votre serveur local. Prérempli avec le modèle proposé, modifiable.'
          : 'Prérempli avec le modèle proposé pour ce fournisseur. Vous pouvez indiquer un autre nom exact de modèle.'));
    }

    if (p.custom_url) {
      champUrl = h('input', { id: 'url-ia', class: 'champ', type: 'url', value: p.base_url ? String(p.base_url) : '', autocomplete: 'off', spellcheck: 'false', autocapitalize: 'off', inputmode: 'url', 'aria-describedby': 'url-aide',
        placeholder: p.local ? 'http://localhost:11434' : 'https://exemple.org/v1', oninput: invalider });
      avance.push(
        h('label', { class: 'etiquette', for: 'url-ia' }, p.local ? 'Adresse du serveur local' : 'Adresse de l’API'),
        champUrl,
        h('p', { class: 'aide', id: 'url-aide' }, p.local
          ? 'Adresse du serveur de modèles sur cet ordinateur.'
          : 'Uniquement une API compatible OpenAI (Chat Completions), généralement terminée par /v1. Les autres protocoles ne sont pas pris en charge. Changer d’adresse demande de saisir la clé à nouveau.'));
    }

    if (p.local && !estExemple(p)) {
      blocs.push(enteteEtapeReglage(2, 'Vérifiez le serveur local'),
        h('p', { class: 'aide' }, p.availability_message ? String(p.availability_message)
          : (p.configured === false ? 'Le serveur local ou le modèle choisi ne répond pas pour le moment.' : 'Aucune clé n’est nécessaire : le modèle tourne sur cet ordinateur.')));
    }
    if (avance.length) {
      // Adresse indispensable (profil compatible OpenAI ou serveur local) : options dépliées d'emblée.
      blocs.push(h('details', { class: 'repli repli-avance', open: !!p.custom_url },
        h('summary', null, h('span', { class: 'repli-resume' },
          h('span', { class: 'repli-titre' }, p.custom_url ? 'Modèle et adresse' : 'Options avancées'),
          h('span', { class: 'repli-valeur' }, [p.model ? String(p.model) : null, p.custom_url && p.base_url ? String(p.base_url) : null].filter(Boolean).join(' · '))),
          h('span', { class: 'repli-action' }, 'Modifier')),
        h('div', { class: 'repli-corps' }, avance)));
    }

    aideTest.textContent = p.local
      ? 'Le test envoie une courte demande au modèle local, sans rien enregistrer.'
      : 'Le test envoie une courte demande au fournisseur, sans rien enregistrer ; il peut consommer quelques jetons.';
    remplacer(details, blocs);
    majBoutons();
  };

  /* Corps de requête et vérifications communes au test et à l'enregistrement. */
  const brouillon = (p) => {
    const corps = { provider: p.id };
    const modele = champModele?.value.trim();
    if (modele) corps.model = modele;
    if (p.custom_url && champUrl) corps.base_url = champUrl.value.trim();
    const cle = champCle?.value.trim();
    if (cle) corps.api_key = cle;
    return corps;
  };

  const signatureBrouillon = (p, corps) => signatureIA(p.id, corps.model ?? p.model, p.custom_url ? corps.base_url : '');

  const verifier = (p, corps) => {
    if (!estExemple(p) && !champModele?.value.trim()) return ['Indiquez le nom du modèle.', champModele];
    if (p.custom_url) {
      if (!corps.base_url) return ['Indiquez l’adresse de l’API.', champUrl];
      if (!urlExterne(corps.base_url)) return ['L’adresse doit commencer par https:// ou http://.', champUrl];
      if (!p.local && p.configured !== false && corps.base_url !== String(p.base_url || '') && !corps.api_key) {
        return ['L’adresse a changé : collez la clé à utiliser avec cette nouvelle adresse.', champCle];
      }
    }
    if (besoinCle(p) && p.configured === false && !corps.api_key && !p.custom_url) {
      return [`Collez la clé d’API de ${libelleFournisseur(p)} pour continuer.`, champCle];
    }
    return null;
  };

  const lancerTest = async () => {
    if (occupe || state.envoi || calcul) return;
    const p = fournisseur(choisi);
    if (!p || estExemple(p)) return;
    const corps = brouillon(p);
    const probleme = verifier(p, corps);
    if (probleme) {
      afficherResultat(false, 'Test impossible', probleme[0]);
      focaliser(probleme[1]);
      return;
    }
    const sig = signatureBrouillon(p, corps);
    dernierTest = null;
    testsIA.delete(String(p.id));
    majResume();
    state.envoi = true;
    bloquer(true);
    occuper(tester, 'Test en cours…');
    ecrireEtat('');
    delete resultat.dataset.perime;
    remplacer(resultat, chargement(p.local ? 'Appel au modèle local…' : `Appel à ${libelleFournisseur(p)}…`));
    try {
      const r = await api.testerConfig(corps);
      if (jeton !== navToken) return;
      if (r?.ok === true) {
        dernierTest = { sig, avecCle: !!corps.api_key };
        if (!corps.api_key && sig === signatureEnregistree(p)) {
          testsIA.set(String(p.id), sig);
          majResume();
        }
        const nonEnregistre = corps.api_key || sig !== signatureEnregistree(p) || String(p.id) !== String(fournisseurActuel());
        afficherResultat(true, 'Connexion réussie',
          [r.model ? `Modèle ${r.model}` : null, dureeReponse(r.latency_ms) ? `réponse en ${dureeReponse(r.latency_ms)}` : null].filter(Boolean).join(' · '),
          r.message ? String(r.message) : null,
          nonEnregistre ? 'Ces réglages ne sont pas encore enregistrés.' : null);
      } else {
        afficherResultat(false, 'La connexion a échoué',
          r?.message ? String(r.message) : 'Le fournisseur n’a pas accepté la demande.',
          dureeReponse(r?.latency_ms) ? `Réponse en ${dureeReponse(r.latency_ms)}.` : null,
          'Corrigez la clé, le modèle ou l’adresse, puis testez à nouveau.');
      }
    } catch (err) {
      if (jeton !== navToken) return;
      afficherResultat(false, 'La connexion a échoué', err.message);
    } finally {
      state.envoi = false;
      if (jeton === navToken) {
        liberer(tester);
        bloquer(false);
      }
    }
  };

  const soumettre = async (e) => {
    e.preventDefault();
    if (occupe || state.envoi || calcul) return;
    const p = fournisseur(choisi);
    if (!p) return;
    const corps = brouillon(p);
    const probleme = verifier(p, corps);
    if (probleme) {
      ecrireEtat(probleme[0], true);
      focaliser(probleme[1]);
      return;
    }
    const sig = signatureBrouillon(p, corps);
    const teste = dernierTest && dernierTest.sig === sig;
    state.envoi = true;
    bloquer(true);
    occuper(enregistrer, 'Enregistrement…');
    ecrireEtat('');
    try {
      await api.enregistrerConfig(corps);
      if (jeton !== navToken) return;
      if (champCle) champCle.value = '';
      // Plusieurs modèles peuvent partager une clé : un enregistrement invalide les anciens tests.
      testsIA.clear();
      if (teste) testsIA.set(String(p.id), sig);
      memoire.ecrire((m) => { m.fournisseur = p.id; });
      await chargerConfig();
      if (jeton !== navToken) return;
      // L'empreinte enregistrée peut différer (modèle par défaut appliqué) : seul un test identique reste valable.
      const apres = fournisseur(p.id);
      if (apres && testsIA.get(String(p.id)) !== signatureEnregistree(apres)) testsIA.delete(String(p.id));
      state.envoi = false;
      notifier(estExemple(p) ? 'Réglages enregistrés : le mode exemple est sélectionné.' : `Réglages enregistrés. Les nouvelles analyses utiliseront ${libelleFournisseur(p)}.`, 'succes');
      peindre(p.id);
      document.getElementById('fournisseur-ia')?.focus();
    } catch (err) {
      if (jeton !== navToken) return;
      liberer(enregistrer);
      ecrireEtat(err.message, true);
    } finally {
      state.envoi = false;
      if (jeton === navToken && enregistrer.isConnected) {
        if (enregistrer.getAttribute('aria-busy') === 'true') liberer(enregistrer);
        bloquer(false);
      }
    }
  };

  const select = h('select', { id: 'fournisseur-ia', class: 'champ', 'aria-describedby': 'fournisseur-ia-aide', onchange: (e) => { choisi = e.target.value; majDetails(); } });
  const places = new Set();
  GROUPES_IA.forEach(([libelle, filtre]) => {
    const membres = liste.filter((p) => !places.has(String(p.id)) && filtre(p));
    if (!membres.length) return;
    membres.forEach((p) => places.add(String(p.id)));
    select.append(h('optgroup', { label: libelle }, membres.map((p) => {
      const notes = [];
      if (String(p.id) === String(fournisseurActuel())) notes.push('actif');
      if (besoinCle(p) && p.configured !== false) notes.push('clé enregistrée');
      return h('option', { value: String(p.id) }, notes.length ? `${libelleFournisseur(p)} (${notes.join(', ')})` : libelleFournisseur(p));
    })));
  });
  const restants = liste.filter((p) => !places.has(String(p.id)));
  restants.forEach((p) => select.append(h('option', { value: String(p.id) }, libelleFournisseur(p))));
  if (choisi != null) select.value = String(choisi);

  const champs = h('fieldset', { class: 'options', disabled: calcul },
    h('legend', { class: 'visuellement-cache' }, 'Configuration de l’IA'),
    enteteEtapeReglage(1, 'Choisissez le fournisseur'),
    h('label', { class: 'etiquette', for: 'fournisseur-ia' }, 'Fournisseur'),
    liste.length ? select : null,
    h('p', { class: 'aide', id: 'fournisseur-ia-aide' }, 'L’IA enregistrée sert aux nouvelles analyses. Les analyses existantes ne changent pas.'),
    details,
    zoneTest);

  const form = h('form', { class: 'carte carte-ia', novalidate: true, 'aria-labelledby': 'ia-titre', onsubmit: soumettre },
    h('h2', { id: 'ia-titre', class: 'carte-titre' }, 'IA qui prépare les propositions'),
    resume,
    calcul && h('p', { class: 'note-fournisseur note-ambre' }, icone('info'), h('span', null, 'Un calcul est en cours. Les réglages IA seront modifiables lorsqu’il sera terminé.')),
    champs,
    h('div', { class: 'envoi' }, h('div', { class: 'envoi-texte' }, etat), calcul ? null : enregistrer));
  majResume();
  majDetails();
  return form;
}

/* Mode serveur (Docker) : l'IA est fixée par l'administrateur, aucun formulaire de clé. */
function sectionIAImposee() {
  const a = fournisseur(fournisseurActuel());
  const resultat = h('div', { class: 'ia-resultat', role: 'status', 'aria-live': 'polite' });
  const tester = h('button', { type: 'button', class: 'bouton bouton-secondaire', onclick: async () => {
    occuper(tester, 'Test en cours…');
    try {
      const r = await api.testerConfig({ provider: a?.id ?? 'faux' });
      remplacer(resultat, h('p', { class: r.ok ? 'succes' : 'erreur' }, String(r.message || '')));
    } catch (e) {
      remplacer(resultat, h('p', { class: 'erreur' }, e.message));
    } finally {
      liberer(tester);
    }
  } }, 'Tester la connexion');
  const ia = a && !estExemple(a);
  return h('section', { class: 'carte', 'aria-labelledby': 'ia-imposee-titre' },
    h('div', { class: 'carte-tete' },
      h('h2', { id: 'ia-imposee-titre', class: 'carte-titre' }, 'IA des analyses'),
      h('span', { class: 'badge badge-neutre' }, 'Fixée par l’administrateur')),
    h('p', null, ia ? `${libelleFournisseur(a)}${a.model ? ` · ${a.model}` : ''}` : 'Aucune IA n’est configurée sur ce serveur.'),
    h('p', { class: 'muet' }, ia
      ? 'Les réglages de l’IA sont définis par l’administrateur de ce serveur : ils ne se changent pas depuis l’interface. L’exemple enregistré reste disponible sans IA.'
      : 'Seuls les exemples enregistrés sont disponibles. Demandez à l’administrateur de configurer le LLM du serveur.'),
    ia && h('div', { class: 'ia-test' }, h('div', { class: 'ia-test-ligne' }, tester), resultat));
}

function sectionCapella() {
  const c = cfg().capella || {};
  const installe = c.installed === true;
  const docker = cfg().capabilities?.runtime === 'docker';
  return h('section', { class: 'carte', 'aria-labelledby': 'capella-titre' },
    h('div', { class: 'carte-tete' },
      h('h2', { id: 'capella-titre', class: 'carte-titre' }, 'Capella'),
      h('span', { class: `badge badge-${installe ? 'vert' : 'neutre'}` }, installe ? 'Détecté' : 'Pas dans cet environnement')),
    docker ? h('p', null, 'L’application Docker génère les modèles, mais ne lance pas Capella sur votre ordinateur.')
      : c.message && h('p', null, String(c.message)),
    installe && h('p', null, [c.version ? `Version ${c.version}` : 'Version inconnue',
      c.requirements ? 'Module Requirements installé' : 'Module Requirements absent'].join(' · ')),
    h('p', { class: 'muet' }, installe
      ? 'Les livrables restent des copies : ouvrez-les dans Capella pour les contrôler.'
      : 'Dans Livrables, téléchargez le ZIP du modèle puis importez-le dans Capella.'));
}

function sectionExemple() {
  const cas = casExemple();
  return h('section', { class: 'carte', 'aria-labelledby': 'exemple-titre' },
    h('h2', { id: 'exemple-titre', class: 'carte-titre' }, 'Mode exemple'),
    h('p', null, 'Utilisable immédiatement, sans clé. Il rejoue une analyse enregistrée pour découvrir le parcours complet ; il ne génère pas de système à partir de vos données.'),
    h('ul', { class: 'cas-liste', role: 'list' }, cas.map((x) => h('li', { class: 'cas' },
      h('div', null, h('p', { class: 'cas-titre' }, String(x.label || 'Exemple enregistré')), x.description && h('p', { class: 'cas-desc' }, String(x.description))),
      boutonExemple(x, 'Explorer')))));
}

function sectionAPropos() {
  const c = cfg();
  return h('section', { class: 'carte carte-discrete' },
    h('p', { class: 'muet' }, [c.app || 'Atelier MBSE', c.version ? `version ${c.version}` : null].filter(Boolean).join(' · ')));
}

/* ---------- Rapport d'usage ---------- */

/* Générateur de l'équipe (sf8.rapport_usage) appliqué aux analyses de cette application : mesures seulement.
   Rien n'est envoyé : l'aperçu montre le fichier exact, téléchargé ensuite par un lien local de livrable. */
const STATUTS_RAPPORT = {
  exporte: 'Exportée', export_incomplet: 'Export incomplet', refuse: 'Refusée', echec: 'Échec',
  en_pause: 'À relire', interrompu: 'Interrompue',
};

function dureeSecondes(v) {
  return typeof v === 'number' && Number.isFinite(v) ? duree(v * 1000) : '—';
}

function libelleIA(llm) {
  return llm === 'faux' ? 'Exemple enregistré' : texte(llm) || '—';
}

function syntheseRapport(r) {
  const s = r.synthese || {};
  const ligne = (libelle, valeur) => h('div', { class: 'rapport-chiffre' }, h('dt', null, libelle), h('dd', null, valeur));
  return h('dl', { class: 'rapport-chiffres' },
    ligne('Analyses', String(s.analyses ?? 0)),
    ligne('Avec une IA réelle', String(s.analyses_llm_reel ?? 0)),
    ligne('Exportées', String(s.exportees ?? 0)),
    ligne('Travail des agents (médiane)', dureeSecondes(s.mediane_duree_agents_s)),
    ligne('Relecture (médiane)', dureeSecondes(s.mediane_duree_relecture_s)),
    ligne('Analyses avec un refus', String(s.analyses_avec_refus ?? 0)));
}

function tableRapport(analyses) {
  if (!analyses.length) return h('p', { class: 'muet' }, 'Aucune analyse enregistrée dans cette application pour le moment.');
  const col = (t) => h('th', { scope: 'col' }, t);
  return h('div', { class: 'table-defilement' }, h('table', { class: 'table' },
    h('caption', { class: 'visuellement-cache' }, 'Mesures par analyse'),
    h('thead', null, h('tr', null, col('Date'), col('Scénario'), col('IA'), col('Statut'), col('Agents'), col('Relecture'),
      col('Corrections'), col('Refus'), col('Fonctions'), col('Exigences'), col('Appels'), col('Tokens'), col('Capella'))),
    h('tbody', null, analyses.map((a) => h('tr', null,
      h('td', null, String(a.date || '').slice(0, 16).replace('T', ' ')),
      h('td', null, texte(a.scenario)),
      h('td', null, libelleIA(a.llm)),
      h('td', null, STATUTS_RAPPORT[a.statut] || texte(a.statut)),
      h('td', null, dureeSecondes(a.duree_agents_s)),
      h('td', null, dureeSecondes(a.duree_relecture_s)),
      h('td', null, texte(a.corrections_auto)),
      h('td', null, texte(a.refus)),
      h('td', null, texte(a.taille?.fonctions)),
      h('td', null, texte(a.taille?.exigences)),
      h('td', null, texte(a.appels_llm)),
      h('td', null, texte(a.tokens)),
      h('td', null, texte(a.validation_capella)))))));
}

function apercuRapport(r) {
  const rapport = r.report || {};
  const analyses = Array.isArray(rapport.analyses) ? rapport.analyses : [];
  const commentaires = analyses.flatMap((a) => (Array.isArray(a.commentaires_refus) ? a.commentaires_refus : []).filter(Boolean));
  const ignorees = Number(rapport.analyses_ignorees) || 0;
  return h('section', { class: 'carte', 'aria-labelledby': 'apercu-rapport-titre' },
    h('div', { class: 'carte-tete' },
      h('h2', { id: 'apercu-rapport-titre', class: 'carte-titre' }, 'Aperçu du fichier'),
      h('span', { class: `badge badge-${r.include_comments ? 'ambre' : 'vert'}` }, r.include_comments ? 'Commentaires inclus' : 'Sans commentaire')),
    h('p', { class: 'muet' }, [`Préparé ${dateLisible(r.prepared_at)}`, nomFichier(r.filename),
      ignorees ? `${pluriel(ignorees, 'analyse en cours ou illisible non incluse', 'analyses en cours ou illisibles non incluses')}` : null].filter(Boolean).join(' · ')),
    syntheseRapport(rapport),
    h('p', { class: 'aide' }, 'La synthèse ne compte que les analyses faites avec une IA réelle ; les exemples enregistrés figurent seulement dans le tableau.'),
    tableRapport(analyses),
    r.include_comments && h('section', null,
      h('h3', { class: 'titre-section' }, 'Commentaires de correction inclus'),
      commentaires.length
        ? h('ul', { class: 'rapport-commentaires', role: 'list' }, commentaires.map((c) => h('li', null, String(c))))
        : h('p', { class: 'muet' }, 'Aucune demande de correction enregistrée.')),
    h('details', { class: 'accordeon' }, h('summary', null, 'Contenu exact du fichier (JSON)'),
      h('pre', { class: 'apercu-texte rapport-json', tabindex: '0', 'aria-label': 'Contenu exact du rapport' }, JSON.stringify(rapport, null, 2))),
    h('div', { class: 'actions' },
      h('a', { class: 'bouton bouton-principal', href: String(r.download_url || ''), download: nomFichier(r.filename) },
        icone('telecharger'), 'Télécharger ce rapport')),
    h('p', { class: 'aide' }, 'Le fichier est enregistré sur ce poste, dans vos exports. Rien n’est envoyé automatiquement : transmettez-le vous-même à l’équipe si vous le souhaitez.'));
}

function vueRapport() {
  titreDocument('Rapport d’usage');
  const jeton = navToken;
  const caseComm = h('input', { type: 'checkbox', id: 'rapport-commentaires' });
  const preparer = h('button', { type: 'button', class: 'bouton bouton-principal' }, 'Préparer l’aperçu');
  const resultat = h('div', { class: 'rapport-resultat', 'aria-live': 'polite' });
  // Changer l'option rend l'aperçu caduc : le lien de téléchargement disparaît jusqu'au prochain aperçu.
  caseComm.addEventListener('change', () => {
    if (resultat.childElementCount) {
      remplacer(resultat, h('p', { class: 'aide' }, 'Option modifiée : préparez un nouvel aperçu avant de télécharger.'));
    }
  });
  preparer.addEventListener('click', async () => {
    if (state.envoi) return;
    state.envoi = true;
    occuper(preparer, 'Préparation…');
    caseComm.disabled = true;
    remplacer(resultat, chargement('Lecture de l’historique de vos analyses…'));
    try {
      const r = await api.rapportUsage({ include_comments: caseComm.checked });
      if (jeton !== navToken) return;
      remplacer(resultat, apercuRapport(r));
      annoncer('Aperçu du rapport prêt.');
    } catch (e) {
      if (jeton !== navToken) return;
      remplacer(resultat, blocErreur(e.message, () => preparer.click()));
    } finally {
      state.envoi = false;
      caseComm.disabled = false;
      if (jeton === navToken) liberer(preparer);
    }
  });
  vue.append(
    h('header', { class: 'page-tete page-tete-simple' },
      h('div', { class: 'page-tete-texte' },
        h('h1', { class: 'titre-page' }, 'Rapport d’usage'),
        h('p', { class: 'sous-titre' }, 'Un résumé chiffré de vos analyses pour aider l’équipe à améliorer l’atelier. Vous voyez le fichier exact avant de le télécharger ; rien n’est envoyé.'))),
    h('div', { class: 'reglages' },
      h('section', { class: 'carte', 'aria-labelledby': 'rapport-contenu-titre' },
        h('h2', { id: 'rapport-contenu-titre', class: 'carte-titre' }, 'Ce que contient le rapport'),
        h('ul', { class: 'recap' },
          h('li', null, icone('check'), h('span', null, 'Des mesures seulement : ni besoin, ni titre, ni nom ou texte d’exigence et de fonction.')),
          h('li', null, icone('check'), h('span', null, 'Aucune clé, aucune adresse d’API, aucun chemin de fichier.')),
          h('li', null, icone('check'), h('span', null, 'Aucun envoi : vous relisez l’aperçu, téléchargez le fichier, puis décidez de le transmettre.'))),
        h('label', { class: 'case', for: 'rapport-commentaires' }, caseComm,
          h('span', null, 'Inclure le texte de mes demandes de correction',
            h('span', { class: 'aide case-aide' }, 'Désactivé par défaut : ces commentaires peuvent citer le système étudié.'))),
        h('div', { class: 'actions' }, preparer)),
      resultat));
  focusTitre();
}

/* ---------- Agents ---------- */

const CONSIGNE_MIN = 5;
const CONSIGNE_MAX = 2000;
const POLL_AGENTS_MS = 5000;

const TITRES_ACTION = {
  help: 'Aide des commandes',
  add: 'Consigne ajoutée',
  reset: 'Consignes réinitialisées',
  unknown: 'Commande non reconnue',
};

const SYNTAXE_COMMANDES = 'Commandes : /aide, /sa, /exigences, /documentaire, /<agent> ajoute : <consigne>, /<agent> reinitialiser.';

function idSur(v) {
  return String(v).replace(/[^\w-]/g, '_');
}

function sectionsDe(v) {
  return (Array.isArray(v) ? v : [])
    .filter((x) => x && typeof x === 'object' && (x.title || x.text))
    .map((x) => ({ titre: texte(x.title) || 'Section', texte: texte(x.text) }));
}

function listeAgents(d) {
  return (Array.isArray(d?.agents) ? d.agents : [])
    .filter((a) => a && a.id != null && String(a.id).trim())
    .map((a) => ({
      id: String(a.id),
      nom: texte(a.label) || `/${a.id}`,
      role: texte(a.role),
      consignes: (Array.isArray(a.instructions) ? a.instructions : []).map(texte).filter((x) => x.trim()),
      texte: texte(a.text),
      sections: sectionsDe(a.sections),
    }));
}

/* Alias et réinitialisation reconnus par le backend (interface/session.py : ALIAS_COMMANDES, REINITIALISER). */
const ALIAS_AGENTS = { sa: 'sa', exigences: 'exigences', exigence: 'exigences', req: 'exigences', documentaire: 'documentaire', doc: 'documentaire' };
const REINITIALISER = /^(?:r[ée]initialiser?|r[ée]initialise|reset|d[ée]faut|par d[ée]faut)\s*$/i;

/* Lecture locale d'une commande, pour la confirmation et l'envoi de la révision ; le backend reste seul juge.
   agent est canonisé (/req -> exigences) pour le dialogue seulement : la commande envoyée reste celle saisie. */
function lireCommande(brut) {
  const m = /^\/(\S+)(?:\s+([\s\S]*))?$/.exec(brut.trim());
  if (!m) return null;
  const reste = (m[2] || '').trim();
  const ajout = /^ajoute[rz]?\b\s*:?\s*([\s\S]*)$/i.exec(reste);
  const nom = m[1].toLowerCase();
  const canonique = Object.prototype.hasOwnProperty.call(ALIAS_AGENTS, nom) ? ALIAS_AGENTS[nom] : null;
  return {
    agent: canonique || nom,
    modifie: reste.length > 0,
    reinit: canonique != null && REINITIALISER.test(reste),
    ajout: ajout ? ajout[1].trim() : null,
  };
}

function normaliserConsigne(t) {
  return String(t).replace(/\s+/g, ' ').trim();
}

function resultatDe(rep, commande) {
  return {
    command: texte(rep?.command) || commande,
    action: String(rep?.action || ''),
    agent: rep?.agent != null ? String(rep.agent) : null,
    changed: rep?.changed,
    text: texte(rep?.text),
    sections: sectionsDe(rep?.sections),
  };
}

function blocTexte(t, libelle) {
  return h('div', { class: 'agent-texte texte-long', tabindex: '0', role: 'region', 'aria-label': libelle }, t);
}

function depliantsContexte(sections, texteBrut, libelle) {
  if (sections.length) {
    return sections.map((x) => h('details', { class: 'accordeon accordeon-compact' },
      h('summary', null, x.titre),
      x.texte ? blocTexte(x.texte, x.titre) : h('p', { class: 'muet' }, 'Section vide.')));
  }
  if (texteBrut) {
    return h('details', { class: 'accordeon accordeon-compact' }, h('summary', null, libelle), blocTexte(texteBrut, libelle));
  }
  return null;
}

async function vueAgents(r) {
  titreDocument('Consignes des agents');
  const jeton = navToken;
  const ui = state.agentsUi;
  const sid = r.sessionId;
  ui.resultat = null;
  const corps = h('div', { class: 'agents' }, chargement('Chargement des agents…'));
  vue.append(
    sid ? h('a', { class: 'retour', href: `#/analyse/${enc(sid)}` }, icone('retour'), 'Retour à l’analyse') : lienRetour(),
    h('header', { class: 'page-tete page-tete-simple' },
      h('div', { class: 'page-tete-texte' },
        h('p', { class: 'surtitre' }, 'Avancé'),
        h('h1', { class: 'titre-page' }, 'Consignes des agents'),
        h('p', { class: 'sous-titre' }, 'Trois agents IA préparent chaque proposition : l’agent SA construit l’analyse système, l’agent Exigences relie les exigences aux fonctions, l’agent documentaire rédige la spécification. Consultez leur rôle et leur contexte, et ajoutez-leur des consignes si besoin.'))),
    corps);
  focusTitre();

  const vivant = () => jeton === navToken;
  const agents = () => listeAgents(ui.data);
  const occupe = () => !!ui.data?.busy;
  let enSuivi = false;

  /* Repeint la page en gardant le focus et les brouillons (conservés dans ui). */
  const peindre = () => {
    if (!vivant()) return;
    const actif = document.activeElement;
    const idFocus = actif && corps.contains(actif) && actif.id ? actif.id : null;
    const liste = agents();
    if (!liste.some((a) => a.id === ui.onglet)) ui.onglet = liste[0]?.id ?? null;
    const courant = liste.find((a) => a.id === ui.onglet) || null;
    remplacer(corps,
      noteAnalyse(),
      portee(),
      occupe() && banniereOccupe(),
      courant
        ? [ongletsAgents(liste), panneauAgent(courant)]
        : etatSimple('Aucun agent n’est déclaré', 'L’application n’a transmis aucun agent. Actualisez ; si le problème persiste, redémarrez l’atelier.', boutonActualiser()),
      sectionCommandes(liste, courant));
    majResultat();
    if (idFocus) document.getElementById(idFocus)?.focus({ preventScroll: true });
  };

  /* Ne repeint que si les consignes ou l'état occupé ont changé, sauf demande explicite. */
  const appliquer = (d, forcer) => {
    const avant = ui.data;
    ui.data = d && typeof d === 'object' ? d : {};
    const change = !avant || avant.revision !== ui.data.revision || !!avant.busy !== !!ui.data.busy;
    if (avant?.busy && !ui.data.busy) annoncer('Le calcul est terminé : les consignes peuvent de nouveau être modifiées.');
    if (forcer || change) peindre();
  };

  const surveiller = () => {
    if (!occupe()) {
      if (enSuivi) { arreterSuivi(); enSuivi = false; }
      return;
    }
    if (enSuivi) return;
    enSuivi = true;
    suivre(async (actifSuivi) => {
      const d = await api.agents(sid);
      if (!actifSuivi()) return false;
      appliquer(d, false);
      if (!d?.busy) { enSuivi = false; return false; }
      return true;
    }, { delai: POLL_AGENTS_MS, surErreur: (e, n) => { if (n >= 5) { enSuivi = false; return false; } return true; } });
  };

  const recharger = async () => {
    try {
      const d = await api.agents(sid);
      if (!vivant()) return;
      appliquer(d, true);
      surveiller();
    } catch (e) {
      if (vivant()) notifier(e.message, 'erreur');
    }
  };

  const recevoir = async (rep) => {
    if (rep && Array.isArray(rep.agents)) {
      appliquer(rep, true);
      surveiller();
    } else {
      await recharger();
    }
  };

  /* 409 : rien n'est renvoyé automatiquement, la version actuelle est rechargée. */
  const conflit = async () => {
    notifier('Les consignes ont changé depuis l’affichage de cette page, ou un calcul a démarré. La version actuelle vient d’être rechargée et rien n’a été renvoyé : vérifiez-la, puis renouvelez votre demande si elle est toujours utile.', 'ambre');
    await recharger();
  };

  const envoyer = (command, modifie) => {
    const corpsReq = { command };
    if (sid) corpsReq.session_id = sid;
    if (modifie && ui.data?.revision != null) corpsReq.revision = ui.data.revision;
    return api.commande(corpsReq);
  };

  const nomDe = (agentId) => {
    const a = agents().find((x) => x.id === agentId);
    return a ? `« ${a.nom} »` : `/${agentId}`;
  };

  const notifierModification = (rep, action, agentId) => {
    if (rep?.changed === false) {
      notifier(texte(rep.text) || 'Aucune modification n’a été enregistrée.', 'ambre');
    } else if (action === 'reset') {
      notifier(`Consignes de ${nomDe(agentId)} réinitialisées. Les consignes par défaut s’appliqueront aux nouvelles analyses et aux prochaines reprises.`, 'succes');
    } else {
      notifier(`Consigne ajoutée à ${nomDe(agentId)}. Elle s’appliquera aux nouvelles analyses et aux prochaines reprises ; son effet n’est pas mesuré par le benchmark.`, 'succes');
    }
  };

  /* Commande de lecture (raccourci, champ) ou d'ajout saisie dans le champ. */
  const executerCommande = async (commande, modifie, declencheur, depuisChamp) => {
    if (state.envoi) return;
    state.envoi = true;
    occuper(declencheur, modifie ? 'Envoi…' : 'Lecture…');
    try {
      const rep = await envoyer(commande, modifie);
      if (!vivant()) return;
      ui.resultat = resultatDe(rep, commande);
      if (depuisChamp) ui.commande = '';
      state.envoi = false;
      liberer(declencheur);
      const action = ui.resultat.action;
      if ((action === 'add' || action === 'reset') && rep?.changed !== false) {
        await recevoir(rep);
        notifierModification(rep, action, ui.resultat.agent);
      } else {
        if (rep && Array.isArray(rep.agents)) appliquer(rep, false);
        if (action === 'add' || action === 'reset') notifierModification(rep, action, ui.resultat.agent);
      }
      if (!vivant()) return;
      const champ = document.getElementById('commande-agents');
      if (champ && depuisChamp) champ.value = '';
      majResultat(true);
    } catch (err) {
      if (!vivant()) return;
      liberer(declencheur);
      if (err.status === 409) {
        state.envoi = false;
        await conflit();
        return;
      }
      ui.resultat = { erreur: err.message, command: commande, modifie };
      majResultat(true);
    } finally {
      state.envoi = false;
    }
  };

  const confirmerReinit = (agentId, declencheur, commande) => {
    if (state.envoi) return;
    if (occupe()) {
      notifier('Une analyse est en cours de calcul : la réinitialisation sera possible à la fin du calcul.', 'ambre');
      return;
    }
    const a = agents().find((x) => x.id === agentId) || null;
    const nom = nomDe(agentId);
    const n = a ? a.consignes.length : null;
    const cmd = commande || `/${agentId} reinitialiser`;
    const erreur = h('p', { class: 'erreur-formulaire', role: 'alert', hidden: true });
    const confirmer = h('button', { type: 'submit', class: 'bouton bouton-danger' }, 'Réinitialiser');
    const annuler = h('button', { type: 'button', class: 'bouton bouton-discret', onclick: () => { if (!state.envoi) dialogue.close(); } }, 'Annuler');
    const idRetour = declencheur?.id || null;
    const dialogue = h('dialog', { class: 'modale', 'aria-labelledby': 'reinit-titre', 'aria-describedby': 'reinit-texte' },
      h('form', { class: 'modale-corps', novalidate: true, onsubmit: async (e) => {
        e.preventDefault();
        if (state.envoi) return;
        state.envoi = true;
        annuler.disabled = true;
        erreur.hidden = true;
        occuper(confirmer, 'Réinitialisation…');
        try {
          const rep = await envoyer(cmd, true);
          state.envoi = false;
          dialogue.close();
          if (!vivant()) return;
          if (commande) {
            ui.commande = '';
            ui.resultat = resultatDe(rep, cmd);
          }
          await recevoir(rep);
          notifierModification(rep, 'reset', agentId);
          if (commande) majResultat(false);
        } catch (err) {
          state.envoi = false;
          if (!vivant()) return;
          if (err.status === 409) {
            dialogue.close();
            await conflit();
            return;
          }
          erreur.textContent = err.message;
          erreur.hidden = false;
          liberer(confirmer);
          annuler.disabled = false;
        } finally {
          state.envoi = false;
        }
      } },
      h('div', { class: 'modale-tete' },
        h('h2', { id: 'reinit-titre', class: 'modale-titre' }, 'Réinitialiser les consignes ?'),
        h('button', { type: 'button', class: 'bouton-icone', 'aria-label': 'Fermer', onclick: () => { if (!state.envoi) dialogue.close(); } }, icone('fermer'))),
      h('p', { id: 'reinit-texte' }, n == null
        ? `Les consignes ajoutées à ${nom} seront retirées, pour toutes les analyses de cette V2.`
        : n === 0
          ? `${nom} n’a aucune consigne ajoutée : la réinitialisation ne changera rien.`
          : `${pluriel(n, 'consigne ajoutée sera retirée', 'consignes ajoutées seront retirées')} de ${nom}, pour toutes les analyses de cette V2.`),
      n ? h('ol', { class: 'consignes consignes-recap' }, a.consignes.map((c) => h('li', null, tronque(c, 160)))) : null,
      h('p', { class: 'muet modale-note' }, 'L’agent reprendra ses consignes par défaut pour les nouvelles analyses et les prochaines reprises. Cette commande ne lance aucune analyse et ne vaut ni accord ni refus.'),
      erreur,
      h('div', { class: 'actions actions-fin' }, annuler, confirmer)));
    dialogue.addEventListener('cancel', (e) => { if (state.envoi) e.preventDefault(); });
    dialogue.addEventListener('close', () => {
      dialogue.remove();
      if (!vivant()) return;
      const cible = (declencheur?.isConnected ? declencheur : null)
        || (idRetour ? document.getElementById(idRetour) : null)
        || document.getElementById('agent-panneau');
      cible?.focus();
    });
    document.body.append(dialogue);
    dialogue.showModal();
    annuler.focus();
  };

  const boutonActualiser = () => {
    const b = h('button', { type: 'button', class: 'bouton bouton-secondaire', onclick: async () => {
      occuper(b, 'Actualisation…');
      await recharger();
      liberer(b);
    } }, 'Actualiser');
    return b;
  };

  const noteAnalyse = () => {
    if (!sid) return null;
    const titre = state.session && String(state.sessionId) === String(sid) ? titreSession(state.session) : null;
    return h('p', { class: 'note-fournisseur agents-note' }, icone('info'),
      h('span', null,
        titre ? `Ouvert depuis l’analyse « ${titre} ». ` : 'Ouvert depuis une analyse. ',
        'Les consignes restent communes à toutes les analyses ; celle-ci en tiendra compte à sa prochaine reprise. ',
        h('a', { href: `#/analyse/${enc(sid)}` }, 'Revenir à l’analyse'), '.'));
  };

  const portee = () => {
    const point = (ic, fort, suite) => h('li', { class: ic === 'alerte' ? 'portee-ambre' : null }, icone(ic),
      h('span', null, h('strong', null, fort), suite));
    return h('section', { class: 'agents-portee', 'aria-labelledby': 'portee-titre' },
      h('h2', { id: 'portee-titre', class: 'titre-section' }, 'Portée des consignes'),
      h('ul', { class: 'agents-portee-liste', role: 'list' },
        point('info', 'Communes à cette V2.', ' Une consigne vaut pour toutes les analyses de cet atelier, même ajoutée depuis une analyse précise.'),
        point('info', 'Appliquées aux nouvelles analyses et aux prochaines reprises.', ' Une proposition déjà calculée n’est pas modifiée rétroactivement.'),
        point('alerte', 'Aucune validation automatique par le benchmark.', ' L’effet d’une consigne n’est pas mesuré : relisez avec attention les propositions qui en tiennent compte.')));
  };

  const banniereOccupe = () => h('section', { class: 'banniere banniere-ambre' }, icone('alerte'),
    h('div', { class: 'banniere-corps' },
      h('p', { class: 'banniere-titre' }, 'Une analyse est en cours de calcul'),
      h('p', { id: 'agents-occupe-texte' }, 'L’ajout et la réinitialisation des consignes sont suspendus jusqu’à la fin du calcul. La consultation et les commandes de lecture restent disponibles ; cette page se met à jour d’elle-même.'),
      h('div', { class: 'actions' }, boutonActualiser())));

  const ongletsAgents = (liste) => {
    const ids = liste.map((a) => a.id);
    const choisir = (id, focus) => {
      ui.onglet = id;
      peindre();
      if (focus) document.getElementById(`agent-onglet-${idSur(id)}`)?.focus();
    };
    return h('div', { class: 'etapes-analyse agents-onglets', role: 'tablist', 'aria-label': 'Agents', onkeydown: (e) => {
      const i = ids.indexOf(ui.onglet);
      let cible = null;
      if (e.key === 'ArrowRight') cible = ids[(i + 1) % ids.length];
      else if (e.key === 'ArrowLeft') cible = ids[(i + ids.length - 1) % ids.length];
      else if (e.key === 'Home') cible = ids[0];
      else if (e.key === 'End') cible = ids[ids.length - 1];
      if (cible != null) { e.preventDefault(); choisir(cible, true); }
    } }, liste.map((a) => {
      const actif = a.id === ui.onglet;
      return h('button', { type: 'button', role: 'tab', id: `agent-onglet-${idSur(a.id)}`, class: 'etape-onglet', 'aria-selected': String(actif), 'aria-controls': 'agent-panneau', tabindex: actif ? '0' : '-1', onclick: () => choisir(a.id, false) },
        h('span', { class: 'etape-libelle' }, a.nom),
        h('span', { class: 'etape-compte' }, a.consignes.length ? pluriel(a.consignes.length, 'consigne', 'consignes') : 'par défaut'));
    }));
  };

  const reglagesIA = () => {
    const d = ui.data || {};
    const p = d.provider != null && d.provider !== '' ? fournisseur(d.provider) : null;
    const max = Number(d.max_corrections);
    const faits = [
      ['Fournisseur', d.provider != null && d.provider !== '' ? (p ? libelleFournisseur(p) : String(d.provider)) : 'Non communiqué'],
      ['Modèle', d.model ? String(d.model) : (estExemple(p) ? 'Aucun (mode exemple)' : 'Non communiqué')],
      ['Corrections automatiques', d.max_corrections != null && Number.isFinite(max) ? `${max} au plus` : 'Non communiqué'],
    ];
    return h('div', null,
      h('dl', { class: 'faits' }, faits.map(([k, v]) => [h('dt', null, k), h('dd', null, v)])),
      sid
        ? h('p', { class: 'aide' }, 'Réglages de cette analyse, épinglés à son lancement : fournisseur, modèle et corrections automatiques restent ceux-ci pour elle. Changer les réglages généraux ne vaut que pour les nouvelles analyses. ', h('a', { href: '#/reglages' }, 'Réglages généraux'), '.')
        : h('p', { class: 'aide' }, 'Réglages communs aux trois agents, utilisés par les nouvelles analyses. ', h('a', { href: '#/reglages' }, 'Modifier dans Réglages'), '.'));
  };

  const panneauAgent = (a) => {
    const s = idSur(a.id);
    const bloque = occupe();
    const n = a.consignes.length;
    const reinit = n && !cfg().settings_locked ? h('button', { type: 'button', class: 'bouton bouton-discret bouton-discret-danger', id: `reinit-${s}`, disabled: bloque,
      'aria-describedby': bloque ? 'agents-occupe-texte' : null, onclick: (e) => confirmerReinit(a.id, e.currentTarget) }, 'Réinitialiser les consignes') : null;

    const apercu = h('code', { class: 'commande-code' });
    const erreur = h('p', { class: 'erreur-formulaire', role: 'alert', id: `consigne-erreur-${s}`, hidden: true });
    const majApercu = () => { apercu.textContent = `/${a.id} ajoute : ${normaliserConsigne(zone.value) || '…'}`; };
    const zone = h('textarea', { id: `consigne-${s}`, class: 'champ champ-texte agent-consigne', rows: 3, maxlength: String(CONSIGNE_MAX), value: ui.brouillons[a.id] || '',
      'aria-describedby': `consigne-aide-${s} consigne-apercu-${s}`, oninput: () => { ui.brouillons[a.id] = zone.value; erreur.hidden = true; majApercu(); } });
    const ajouterBtn = h('button', { type: 'submit', class: 'bouton bouton-principal', id: `ajouter-${s}`, disabled: bloque, 'aria-describedby': bloque ? 'agents-occupe-texte' : null }, 'Ajouter la consigne');
    majApercu();

    const signaler = (msg) => { erreur.textContent = msg; erreur.hidden = false; zone.focus(); };
    const formulaire = h('form', { class: 'agent-ajout', novalidate: true, 'aria-labelledby': `ajout-titre-${s}`, onsubmit: async (e) => {
      e.preventDefault();
      if (state.envoi) return;
      if (occupe()) return signaler('Une analyse est en cours de calcul : la consigne pourra être ajoutée à la fin du calcul. Votre texte est conservé.');
      const t = normaliserConsigne(zone.value);
      if (t.length < CONSIGNE_MIN) return signaler(`Rédigez la consigne en quelques mots (${CONSIGNE_MIN} caractères au moins).`);
      if (t.length > CONSIGNE_MAX) return signaler(`La consigne dépasse ${CONSIGNE_MAX} caractères : raccourcissez-la.`);
      state.envoi = true;
      erreur.hidden = true;
      occuper(ajouterBtn, 'Ajout…');
      try {
        const rep = await envoyer(`/${a.id} ajoute : ${t}`, true);
        if (!vivant()) return;
        state.envoi = false;
        if (rep?.changed === false) {
          liberer(ajouterBtn);
          if (rep && Array.isArray(rep.agents)) appliquer(rep, false);
          const zoneErreur = document.getElementById(`consigne-erreur-${s}`);
          if (zoneErreur) { zoneErreur.textContent = texte(rep.text) || 'Aucune consigne n’a été ajoutée.'; zoneErreur.hidden = false; }
          return;
        }
        ui.brouillons[a.id] = '';
        await recevoir(rep);
        notifierModification(rep, 'add', a.id);
      } catch (err) {
        if (!vivant()) return;
        liberer(ajouterBtn);
        if (err.status === 409) {
          state.envoi = false;
          await conflit();
          return;
        }
        erreur.textContent = err.message;
        erreur.hidden = false;
      } finally {
        state.envoi = false;
      }
    } },
    h('h3', { id: `ajout-titre-${s}`, class: 'titre-section' }, 'Ajouter une consigne'),
    h('label', { class: 'etiquette', for: `consigne-${s}` }, `Consigne pour ${a.nom}`),
    zone,
    h('p', { class: 'aide', id: `consigne-aide-${s}` }, 'Une instruction courte et vérifiable, par exemple : « Nommer chaque fonction par un verbe à l’infinitif. » Les retours à la ligne sont remplacés par des espaces.'),
    h('p', { class: 'aide', id: `consigne-apercu-${s}` }, 'Commande envoyée : ', apercu),
    erreur,
    h('div', { class: 'envoi' },
      h('p', { class: `aide-envoi${bloque ? ' aide-envoi-bloque' : ''}` }, bloque
        ? 'Ajout suspendu pendant le calcul en cours.'
        : 'Commune à toutes les analyses de cette V2. Non mesurée par le benchmark.'),
      ajouterBtn));

    return h('section', { id: 'agent-panneau', class: 'agent-panneau', role: 'tabpanel', 'aria-labelledby': `agent-onglet-${s}`, tabindex: '-1' },
      h('header', { class: 'agent-tete' },
        h('div', { class: 'agent-tete-texte' },
          h('h2', { class: 'agent-titre' }, a.nom),
          a.role ? h('p', { class: 'agent-role' }, a.role) : h('p', { class: 'muet' }, 'Rôle non communiqué par l’application.')),
        h('code', { class: 'commande-code', title: `Commande de consultation de ${a.nom}` }, `/${a.id}`)),
      h('section', { class: 'agent-bloc', 'aria-labelledby': `consignes-titre-${s}` },
        h('div', { class: 'agent-bloc-tete' },
          h('h3', { id: `consignes-titre-${s}`, class: 'titre-section' }, 'Consignes ajoutées', h('span', { class: 'compte' }, String(n))),
          reinit),
        n
          ? h('ol', { class: 'consignes' }, a.consignes.map((c) => h('li', null, c)))
          : h('p', { class: 'muet' }, 'Aucune consigne ajoutée : l’agent suit ses consignes par défaut.')),
      cfg().settings_locked
        ? h('p', { class: 'aide', id: `consignes-fixees-${s}` }, 'Consignes fixées par l’administrateur de ce serveur : elles valent pour tous les ingénieurs. Le contexte de l’agent reste consultable.')
        : formulaire,
      h('div', { class: 'agent-depliants' },
        h('details', { class: 'accordeon accordeon-compact' }, h('summary', null, sid ? 'Réglages IA de cette analyse' : 'Réglages IA'), reglagesIA()),
        h('div', { class: 'agent-contexte' },
          h('h3', { class: 'titre-section' }, 'Contexte détaillé'),
          h('p', { class: 'aide' }, 'Ce que l’agent reçoit en plus de vos données. Ouvrez une section pour la lire.'),
          depliantsContexte(a.sections, a.texte, 'Contexte complet') || h('p', { class: 'muet' }, 'Aucun contexte n’a été transmis pour cet agent.'))));
  };

  const rendreResultat = (r) => {
    if (r.erreur) {
      return blocErreur(r.erreur, r.modifie ? null : () => executerCommande(r.command, false, null, false));
    }
    const ag = agents().find((a) => a.id === r.agent) || null;
    const modif = r.action === 'add' || r.action === 'reset';
    const inconnue = r.action === 'unknown' || !r.action;
    const sansEffet = modif && r.changed === false;
    const ton = inconnue || sansEffet ? 'ambre' : (modif ? 'vert' : 'neutre');
    const titre = r.action === 'context' ? `Contexte de ${ag ? ag.nom : 'l’agent'}` : (TITRES_ACTION[r.action] || 'Résultat de la commande');
    return h('article', { class: `commande-resultat commande-resultat-${ton}`, 'aria-labelledby': 'commande-resultat-titre' },
      h('div', { class: 'commande-resultat-tete' },
        h('div', { class: 'commande-resultat-titres' },
          h('h3', { id: 'commande-resultat-titre', class: 'titre-section', tabindex: '-1' }, titre),
          h('code', { class: 'commande-code' }, r.command)),
        h('button', { type: 'button', class: 'bouton-icone', 'aria-label': 'Effacer le résultat', onclick: () => {
          ui.resultat = null;
          majResultat(false);
          document.getElementById('commande-agents')?.focus();
        } }, icone('fermer'))),
      inconnue && [
        h('p', null, r.text || 'Cette commande n’est pas reconnue. Rien n’a été modifié.'),
        h('p', { class: 'aide' }, SYNTAXE_COMMANDES)],
      sansEffet && h('p', null, r.text || 'Aucune modification n’a été enregistrée.'),
      modif && !sansEffet && [
        r.text && h('p', { class: 'texte-long' }, r.text),
        h('p', { class: 'aide' }, 'Commune à toutes les analyses de cette V2, appliquée aux nouvelles analyses et aux prochaines reprises. Non mesurée par le benchmark.')],
      r.action === 'context' && [
        depliantsContexte(r.sections, r.text, 'Contexte complet') || h('p', { class: 'muet' }, 'Aucun contexte transmis.'),
        ag && ag.id !== ui.onglet && h('div', { class: 'actions' }, h('button', { type: 'button', class: 'bouton bouton-secondaire', onclick: () => {
          ui.onglet = ag.id;
          peindre();
          document.getElementById('agent-panneau')?.focus();
        } }, `Ouvrir la fiche de ${ag.nom}`))],
      // Aide, ou action que cette version de l'interface ne connaît pas encore : texte brut.
      !inconnue && !modif && r.action !== 'context' && [
        r.text && h('p', { class: 'texte-long' }, r.text),
        r.sections.length ? depliantsContexte(r.sections, '', '') : null]);
  };

  /* La zone de résultat est recréée à chaque peinture : on la remplit après coup. */
  const majResultat = (montrer) => {
    const z = document.getElementById('agents-resultat');
    if (!z) return;
    remplacer(z, ui.resultat ? rendreResultat(ui.resultat) : null);
    if (montrer && ui.resultat) {
      const r = ui.resultat;
      annoncer(r.erreur ? `La commande ${r.command} a échoué.` : `Résultat de la commande ${r.command} affiché.`);
      z.scrollIntoView({ behavior: mouvementReduit() ? 'auto' : 'smooth', block: 'nearest' });
    }
  };

  const sectionCommandes = (liste, courant) => {
    const d = ui.data || {};
    const erreur = h('p', { id: 'commande-erreur', class: 'erreur-formulaire', role: 'alert', hidden: true });
    const champ = h('input', { id: 'commande-agents', class: 'champ', type: 'text', value: ui.commande, autocomplete: 'off', spellcheck: 'false', autocapitalize: 'off',
      placeholder: '/aide', 'aria-describedby': 'commande-aide', oninput: (e) => { ui.commande = e.target.value; erreur.hidden = true; } });
    const executer = h('button', { type: 'submit', class: 'bouton bouton-principal bouton-compact', id: 'commande-executer' }, 'Exécuter');
    const signaler = (msg) => { erreur.textContent = msg; erreur.hidden = false; champ.focus(); };
    const remplir = (t) => {
      ui.commande = t;
      champ.value = t;
      erreur.hidden = true;
      champ.focus();
      champ.setSelectionRange(t.length, t.length);
    };

    const raccourcis = [['/aide', 'Afficher l’aide des commandes'], ...liste.map((a) => [`/${a.id}`, `Afficher le contexte de ${a.nom}`])];
    const puces = raccourcis.map(([cmd, libelle], i) => {
      const b = h('button', { type: 'button', class: 'puce', id: `raccourci-${i}`, title: libelle, 'aria-label': `${cmd} : ${libelle}`, onclick: () => executerCommande(cmd, false, b, false) }, cmd);
      return b;
    });
    const modeles = courant ? [
      h('button', { type: 'button', class: 'puce puce-modele', id: 'modele-ajout', onclick: () => remplir(`/${courant.id} ajoute : `) }, `/${courant.id} ajoute : …`),
      h('button', { type: 'button', class: 'puce puce-modele', id: 'modele-reinit', onclick: () => remplir(`/${courant.id} reinitialiser`) }, `/${courant.id} reinitialiser`),
    ] : [];

    const formulaire = h('form', { class: 'commande-form', novalidate: true, onsubmit: (e) => {
      e.preventDefault();
      if (state.envoi) return;
      const t = champ.value.trim();
      if (!t) return signaler('Saisissez une commande, par exemple /aide.');
      if (!t.startsWith('/')) return signaler('Une commande commence par « / », par exemple /aide. Ce champ ne lance pas d’analyse : pour analyser un système, utilisez « Nouvelle analyse ».');
      if (t.length > CONSIGNE_MAX + 40) return signaler('Cette commande est trop longue.');
      const c = lireCommande(t);
      if (!c) return signaler(`Commande illisible. ${SYNTAXE_COMMANDES}`);
      if (c.modifie && occupe()) return signaler('Une analyse est en cours de calcul : les consignes ne peuvent pas être modifiées pour l’instant. Les commandes de lecture restent disponibles.');
      if (c.reinit) { confirmerReinit(c.agent, executer, t); return; }
      if (c.ajout !== null && normaliserConsigne(c.ajout).length < CONSIGNE_MIN) return signaler('Ajoutez le texte de la consigne après « : », en quelques mots au moins.');
      erreur.hidden = true;
      executerCommande(t, c.modifie, executer, true);
    } },
    h('label', { class: 'etiquette', for: 'commande-agents' }, 'Commande'),
    h('div', { class: 'champ-groupe' }, champ, executer),
    h('p', { class: 'aide', id: 'commande-aide' }, `${SYNTAXE_COMMANDES} Une réinitialisation demande toujours confirmation.`),
    erreur);

    const aide = d.help;
    const aideComplete = aide && (typeof aide === 'string' ? aide.trim() : true)
      ? h('details', { class: 'accordeon accordeon-compact' }, h('summary', null, 'Aide complète des commandes'),
        Array.isArray(aide)
          ? h('ul', { class: 'liste-simple' }, aide.map((x) => h('li', null, texte(x))))
          : blocTexte(texte(aide), 'Aide complète des commandes'))
      : null;

    return h('section', { class: 'carte agents-commandes', 'aria-labelledby': 'commandes-titre' },
      h('h2', { id: 'commandes-titre', class: 'carte-titre' }, 'Commandes'),
      h('p', { class: 'muet' }, 'Les mêmes actions avec la syntaxe du chat. Une commande ne lance jamais d’analyse et ne vaut ni accord ni refus d’une proposition.'),
      h('div', { class: 'raccourcis' },
        h('p', { class: 'raccourcis-titre', id: 'raccourcis-lecture' }, 'Consulter'),
        h('div', { class: 'puces', role: 'group', 'aria-labelledby': 'raccourcis-lecture' }, puces),
        modeles.length ? [
          h('p', { class: 'raccourcis-titre', id: 'raccourcis-modeles' }, `Préparer une commande pour ${courant.nom}`),
          h('div', { class: 'puces', role: 'group', 'aria-labelledby': 'raccourcis-modeles' }, modeles)] : null),
      formulaire,
      aideComplete,
      h('div', { id: 'agents-resultat', class: 'agents-resultat' }));
  };

  try {
    const d = await api.agents(sid);
    if (!vivant()) return;
    appliquer(d, true);
    surveiller();
  } catch (e) {
    if (!vivant()) return;
    corps.replaceChildren(blocErreur(e.message, () => render()));
  }
}

/* ---------- Démarrage ---------- */

async function demarrer() {
  vue.replaceChildren(chargement('Ouverture de l’atelier…'));
  try {
    await chargerConfig();
  } catch (e) {
    vue.replaceChildren(h('h1', { class: 'titre-page' }, 'Atelier MBSE'), blocErreur(e.message, demarrer));
    return;
  }
  render();
}

installerMenuPlus();
window.addEventListener('hashchange', render);
document.getElementById('lien-evitement').addEventListener('click', (e) => {
  e.preventDefault();
  vue.focus();
});
demarrer();
