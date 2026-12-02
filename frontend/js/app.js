"use strict";

/*
 * CHAOS CONTROL CENTER
 * Phase 49.6 : Performance Analytics
 *
 * Historical results only.
 * No fault injection or Oracle modification.
 */

const SOURCES = {
    oracle: "data/benchmark_synthese.json",
    fastapi: "data/benchmark_fastapi_synthese.json"
};

function formater(nombre, decimales = 2) {
    return Number(nombre).toLocaleString("fr-FR", {
        minimumFractionDigits: decimales,
        maximumFractionDigits: decimales
    });
}

async function lireJSON(chemin) {
    const reponse = await fetch(chemin, {
        cache: "no-store"
    });

    if (!reponse.ok) {
        throw new Error(
            `Chargement impossible : ${chemin} (${reponse.status})`
        );
    }

    return reponse.json();
}

function verifierDonnees(donnees, source) {
    const niveaux = [5, 10, 15, 25];

    if (!Array.isArray(donnees) || donnees.length !== 4) {
        throw new Error(`Structure incorrecte : ${source}`);
    }

    donnees.sort((a, b) => a.clients - b.clients);

    donnees.forEach((ligne, index) => {
        const champs = [
            "clients",
            "essais_valides",
            "requetes_reussies",
            "debit_moyen",
            "p95_median_ms",
            "erreurs"
        ];

        const valide = champs.every(
            champ => typeof ligne[champ] === "number"
                && Number.isFinite(ligne[champ])
                && ligne[champ] >= 0
        );

        if (!valide || ligne.clients !== niveaux[index]) {
            throw new Error(`Valeurs incorrectes : ${source}`);
        }
    });

    return donnees;
}

function afficherStatistiques(oracle, fastapi) {
    const total = (donnees, champ) =>
        donnees.reduce((somme, ligne) => somme + ligne[champ], 0);

    document.getElementById("sql-requests").textContent =
        formater(total(oracle, "requetes_reussies"), 0);

    document.getElementById("http-requests").textContent =
        formater(total(fastapi, "requetes_reussies"), 0);

    document.getElementById("benchmark-count").textContent =
        formater(
            total(oracle, "essais_valides") +
            total(fastapi, "essais_valides"),
            0
        );
}

function ajouterTexte(parent, texte, style = {}) {
    const element = document.createElement("div");

    element.textContent = texte;
    Object.assign(element.style, style);

    parent.appendChild(element);
    return element;
}

function creerSectionBarres(titre, donnees, champ, couleur, maximum, unite) {
    const section = document.createElement("div");

    section.style.width = "100%";
    section.style.marginBottom = "18px";

    ajouterTexte(section, titre, {
        color: couleur,
        fontWeight: "700",
        marginBottom: "12px"
    });

    donnees.forEach(ligne => {
        const ligneHTML = document.createElement("div");

        Object.assign(ligneHTML.style, {
            display: "flex",
            alignItems: "center",
            gap: "10px",
            marginBottom: "10px"
        });

        ajouterTexte(ligneHTML, `${ligne.clients} cl.`, {
            width: "43px",
            flexShrink: "0",
            color: "#91a0b7",
            fontSize: "12px"
        });

        const piste = document.createElement("div");

        Object.assign(piste.style, {
            height: "13px",
            background: "#263348",
            borderRadius: "6px",
            overflow: "hidden",
            flex: "1"
        });

        const barre = document.createElement("div");

        const pourcentage = maximum > 0
            ? (ligne[champ] / maximum) * 100
            : 0;

        Object.assign(barre.style, {
            width: `${pourcentage}%`,
            height: "100%",
            background: couleur,
            borderRadius: "6px"
        });

        piste.appendChild(barre);
        ligneHTML.appendChild(piste);

        ajouterTexte(
            ligneHTML,
            `${formater(ligne[champ])} ${unite}`,
            {
                width: "98px",
                flexShrink: "0",
                textAlign: "right",
                fontSize: "11px",
                color: "#eaf0fa"
            }
        );

        section.appendChild(ligneHTML);
    });

    return section;
}

function afficherGraphiques(oracle, fastapi) {
    const debit = document.getElementById("throughput-chart");
    const latence = document.getElementById("latency-chart");

    debit.replaceChildren();
    latence.replaceChildren();

    [debit, latence].forEach(conteneur => {
        conteneur.style.display = "block";
        conteneur.style.textAlign = "left";
    });

    const debitMax = Math.max(
        ...oracle.map(ligne => ligne.debit_moyen),
        ...fastapi.map(ligne => ligne.debit_moyen)
    );

    debit.appendChild(creerSectionBarres(
        "Oracle SQL",
        oracle,
        "debit_moyen",
        "#38bdf8",
        debitMax,
        "req/s"
    ));

    debit.appendChild(creerSectionBarres(
        "FastAPI HTTP",
        fastapi,
        "debit_moyen",
        "#34d399",
        debitMax,
        "req/s"
    ));

    ajouterTexte(
        debit,
        "Échelle commune, mais opérations SQL et HTTP différentes.",
        {fontSize: "11px", color: "#91a0b7"}
    );

    const oracleP95Max = Math.max(
        ...oracle.map(ligne => ligne.p95_median_ms)
    );

    const fastapiP95Max = Math.max(
        ...fastapi.map(ligne => ligne.p95_median_ms)
    );

    latence.appendChild(creerSectionBarres(
        "Oracle SQL — P95 médian",
        oracle,
        "p95_median_ms",
        "#38bdf8",
        oracleP95Max,
        "ms"
    ));

    latence.appendChild(creerSectionBarres(
        "FastAPI HTTP — P95 médian",
        fastapi,
        "p95_median_ms",
        "#34d399",
        fastapiP95Max,
        "ms"
    ));

    ajouterTexte(
        latence,
        "Échelles indépendantes pour les deux groupes.",
        {fontSize: "11px", color: "#91a0b7"}
    );
}

function afficherTableau(oracle, fastapi) {
    const corps = document.getElementById("benchmark-body");

    corps.replaceChildren();

    const groupes = [
        {nom: "Oracle SQL", donnees: oracle},
        {nom: "FastAPI HTTP", donnees: fastapi}
    ];

    groupes.forEach(groupe => {
        groupe.donnees.forEach(ligne => {
            const tr = document.createElement("tr");

            const valeurs = [
                groupe.nom,
                ligne.clients,
                `${formater(ligne.debit_moyen)} req/s`,
                `${formater(ligne.p95_median_ms, 3)} ms`,
                ligne.erreurs
            ];

            valeurs.forEach(valeur => {
                const td = document.createElement("td");
                td.textContent = valeur;
                tr.appendChild(td);
            });

            corps.appendChild(tr);
        });
    });
}

async function initialiserDashboard() {
    try {
        const [donneesOracle, donneesFastAPI] = await Promise.all([
            lireJSON(SOURCES.oracle),
            lireJSON(SOURCES.fastapi)
        ]);

        const oracle = verifierDonnees(
            donneesOracle,
            "Oracle SQL"
        );

        const fastapi = verifierDonnees(
            donneesFastAPI,
            "FastAPI HTTP"
        );

        afficherStatistiques(oracle, fastapi);
        afficherGraphiques(oracle, fastapi);
        afficherTableau(oracle, fastapi);

        console.log(
            "Chaos Control Center : donnees historiques chargees."
        );

    } catch (erreur) {
        console.error("Erreur dashboard :", erreur);

        document.getElementById("throughput-chart").textContent =
            "Impossible de charger les donnees historiques.";

        document.getElementById("latency-chart").textContent =
            "Verification des fichiers JSON necessaire.";

        const corps = document.getElementById("benchmark-body");
        corps.replaceChildren();

        const tr = document.createElement("tr");
        const td = document.createElement("td");

        td.colSpan = 5;
        td.textContent = "Chargement des benchmarks impossible.";

        tr.appendChild(td);
        corps.appendChild(tr);
    }
}

document.addEventListener("DOMContentLoaded", initialiserDashboard);

// ==========================================
// CHAOS CONTROL CENTER - LIVE HEALTH
// ==========================================

const HEALTH_ENDPOINT = "http://127.0.0.1:8001/lab/health";
const HEALTH_INTERVAL_MS = 15000;

const HEALTH_COLORS = {
    healthy: "#34d399",
    degraded: "#fbbf24",
    unavailable: "#fb7185",
    unknown: "#91a0b7"
};

const HEALTH_LABELS = {
    healthy: "Healthy",
    degraded: "Degraded",
    unavailable: "Unavailable",
    unknown: "Unknown"
};

const HEALTH_SERVICES = {
    oracle: "oracle-status",
    fastapi: "api-status",
    toxiproxy: "proxy-status",
    prometheus: "prometheus-status",
    grafana: "grafana-status"
};

function afficherEtat(element, etat) {
    if (!element) return;

    const statut = HEALTH_LABELS[etat] ? etat : "unknown";

    element.textContent = HEALTH_LABELS[statut];
    element.style.color = HEALTH_COLORS[statut];
    element.style.backgroundColor = HEALTH_COLORS[statut] + "18";
}

function supervisionIndisponible() {
    const global = document.getElementById("lab-status");

    global.textContent = "Health API: Unreachable";
    global.style.color = HEALTH_COLORS.unavailable;

    for (const id of Object.values(HEALTH_SERVICES)) {
        afficherEtat(document.getElementById(id), "unknown");
    }

    const fautes = document.getElementById("active-faults");
    fautes.textContent = "Unknown";
    fautes.style.color = HEALTH_COLORS.unknown;
}

function afficherSupervision(donnees) {
    if (!donnees || !donnees.services) {
        throw new Error("Reponse Health API invalide");
    }

    const global = document.getElementById("lab-status");
    const etat = donnees.lab_status;

    global.textContent = "Laboratory: " + (
        HEALTH_LABELS[etat] || "Unknown"
    );

    global.style.color =
        HEALTH_COLORS[etat] || HEALTH_COLORS.unknown;

    for (const [nom, id] of Object.entries(HEALTH_SERVICES)) {
        const service = donnees.services[nom];

        afficherEtat(
            document.getElementById(id),
            service ? service.status : "unknown"
        );
    }

    const fautes = document.getElementById("active-faults");
    const nombre = donnees.active_faults;

    if (Number.isInteger(nombre) && nombre >= 0) {
        fautes.textContent = String(nombre);
        fautes.style.color = nombre === 0
            ? HEALTH_COLORS.healthy
            : HEALTH_COLORS.unavailable;
    } else {
        fautes.textContent = "Unknown";
        fautes.style.color = HEALTH_COLORS.unknown;
    }
}

async function actualiserSupervision() {
    const controleur = new AbortController();

    const limite = setTimeout(() => {
        controleur.abort();
    }, 12000);

    try {
        const reponse = await fetch(HEALTH_ENDPOINT, {
            method: "GET",
            mode: "cors",
            credentials: "omit",
            cache: "no-store",
            signal: controleur.signal
        });

        if (!reponse.ok) {
            throw new Error("Health API HTTP " + reponse.status);
        }

        const donnees = await reponse.json();

        afficherSupervision(donnees);

    } catch (erreur) {
        console.warn("Supervision indisponible :", erreur);
        supervisionIndisponible();

    } finally {
        clearTimeout(limite);

        setTimeout(
            actualiserSupervision,
            HEALTH_INTERVAL_MS
        );
    }
}

document.addEventListener(
    "DOMContentLoaded",
    actualiserSupervision
);

// ==========================================
// CHAOS CONTROL CENTER - EMERGENCY STOP UI
// ==========================================

const EMERGENCY_ENDPOINT =
    "http://127.0.0.1:8001/lab/emergency-stop";

function afficherMessageEmergency(message, couleur) {
    const element = document.getElementById("emergency-status");

    if (!element) return;

    element.textContent = message;
    element.style.color = couleur;
}

async function executerEmergencyStop() {
    const bouton = document.getElementById("emergency-stop");

    const confirmation = window.prompt(
        "ARRET D'URGENCE DU LABORATOIRE LOCAL\n\n" +
        "Cette action supprime les perturbations Toxiproxy " +
        "et reactive le proxy Oracle.\n\n" +
        "Tapez ARRET pour confirmer :"
    );

    if (confirmation !== "ARRET") {
        afficherMessageEmergency(
            "Action annulee : confirmation non fournie.",
            "#fbbf24"
        );
        return;
    }

    bouton.disabled = true;

    afficherMessageEmergency(
        "Arret d'urgence en cours...",
        "#fbbf24"
    );

    const controleur = new AbortController();
    const limite = setTimeout(
        () => controleur.abort(),
        55000
    );

    try {
        const reponse = await fetch(EMERGENCY_ENDPOINT, {
            method: "POST",
            mode: "cors",
            credentials: "omit",
            headers: {
                "X-Lab-Confirm": "STOP_LOCAL_FAULTS"
            },
            signal: controleur.signal
        });

        if (!reponse.ok) {
            throw new Error(
                "Emergency Stop HTTP " + reponse.status
            );
        }

        const resultat = await reponse.json();

        if (
            resultat.status !== "restored" ||
            resultat.proxy_enabled !== true ||
            resultat.active_faults !== 0
        ) {
            throw new Error(
                "Restauration du proxy non confirmee."
            );
        }

        afficherMessageEmergency(
            "Proxy Oracle retabli. Verification des services...",
            "#34d399"
        );

        // Verification independante de la sante Oracle.
        try {
            const controle = new AbortController();
            const delai = setTimeout(
                () => controle.abort(),
                10000
            );

            let etat;

            try {
                const health = await fetch(HEALTH_ENDPOINT, {
                    method: "GET",
                    mode: "cors",
                    credentials: "omit",
                    cache: "no-store",
                    signal: controle.signal
                });

                if (!health.ok) {
                    throw new Error(
                        "Health API HTTP " + health.status
                    );
                }

                etat = await health.json();

            } finally {
                clearTimeout(delai);
            }

            afficherSupervision(etat);

            if (etat.lab_status === "healthy") {
                afficherMessageEmergency(
                    "Retablissement confirme. Laboratoire Healthy.",
                    "#34d399"
                );
            } else {
                afficherMessageEmergency(
                    "Proxy retabli. Certains services restent a verifier.",
                    "#fbbf24"
                );
            }

        } catch (erreurHealth) {
            afficherMessageEmergency(
                "Proxy retabli. Sante Oracle a verifier separement.",
                "#fbbf24"
            );
        }

    } catch (erreur) {
        console.error("Emergency Stop :", erreur);

        afficherMessageEmergency(
            "Echec ou resultat incertain. " +
            "Verifier Toxiproxy et relancer la procedure " +
            "d'urgence locale si necessaire.",
            "#fb7185"
        );

    } finally {
        clearTimeout(limite);
        bouton.disabled = false;
    }
}

function initialiserEmergencyStop() {
    const bouton = document.getElementById("emergency-stop");

    if (!bouton) return;

    // Ne jamais activer le controle hors du frontend local.
    if (window.location.origin !== "http://127.0.0.1:5500") {
        afficherMessageEmergency(
            "Emergency Stop indisponible hors du laboratoire local.",
            "#fb7185"
        );
        return;
    }

    bouton.disabled = false;

    afficherMessageEmergency(
        "Controle local pret. Confirmation obligatoire avant execution.",
        "#91a0b7"
    );

    bouton.addEventListener("click", executerEmergencyStop);
}

document.addEventListener(
    "DOMContentLoaded",
    initialiserEmergencyStop
);

// ==========================================
// CHAOS CONTROL CENTER - NETWORK LATENCY UI
// ==========================================

const LATENCY_ENDPOINT =
    "http://127.0.0.1:8001/lab/latency/start";

let networkLatencyEnCours = false;

function afficherStatutNetworkLatency(message, couleur = "#91a0b7") {
    const element = document.getElementById(
        "network-latency-status"
    );

    if (!element) return;

    element.textContent = message;
    element.style.color = couleur;
}

function attendreNetworkLatency(ms) {
    return new Promise(resolve => setTimeout(resolve, ms));
}

async function lireEtatNetworkLatency() {
    const controleur = new AbortController();
    const timer = setTimeout(() => controleur.abort(), 10000);

    try {
        const reponse = await fetch(HEALTH_ENDPOINT, {
            method: "GET",
            mode: "cors",
            credentials: "omit",
            cache: "no-store",
            signal: controleur.signal
        });

        if (!reponse.ok) {
            throw new Error("Health HTTP " + reponse.status);
        }

        return await reponse.json();

    } finally {
        clearTimeout(timer);
    }
}

async function verifierDisponibiliteNetworkLatency(
    silencieux = false
) {
    const bouton = document.getElementById(
        "run-network-latency"
    );

    if (!bouton || networkLatencyEnCours) return;

    bouton.disabled = true;

    if (window.location.origin !== "http://127.0.0.1:5500") {
        afficherStatutNetworkLatency(
            "Controle indisponible hors du frontend local.",
            "#f87171"
        );
        return;
    }

    try {
        const [etat, droits] = await Promise.all([
            lireEtatNetworkLatency(),
            lireAutorisationsCCC()
        ]);

        if (
            etat.lab_status !== "healthy" ||
            !droits.network_latency_enabled ||
            droits.experiment_active
        ) {
            afficherStatutNetworkLatency(
                "Network Latency indisponible ou non autorise.",
                "#fbbf24"
            );
            return;
        }

        bouton.disabled = false;

        if (!silencieux) {
            afficherStatutNetworkLatency(
                "Pret : latence 150 ms, watchdog 30 s.",
                "#34d399"
            );
        }

    } catch (erreur) {
        afficherStatutNetworkLatency(
            "FastAPI indisponible : experience bloquee.",
            "#f87171"
        );
    }
}

async function executerNetworkLatency() {
    if (networkLatencyEnCours) return;

    const bouton = document.getElementById(
        "run-network-latency"
    );

    if (!bouton || bouton.disabled) return;

    const confirmation = window.prompt(
        "NETWORK LATENCY - LABORATOIRE LOCAL\n\n" +
        "Injection : 150 ms sur oracle-proxy\n" +
        "Watchdog : restauration apres 30 secondes\n\n" +
        "Tapez LATENCE pour confirmer :"
    );

    if (confirmation !== "LATENCE") {
        afficherStatutNetworkLatency(
            "Experience annulee : confirmation non fournie."
        );
        return;
    }

    networkLatencyEnCours = true;
    bouton.disabled = true;
    bouton.setAttribute("aria-busy", "true");

    afficherStatutNetworkLatency(
        "Verification du laboratoire...",
        "#fbbf24"
    );

    try {
        const etatInitial = await lireEtatNetworkLatency();

        if (etatInitial.lab_status !== "healthy") {
            throw new Error("Laboratoire non Healthy.");
        }

        afficherStatutNetworkLatency(
            "Demarrage du watchdog et injection...",
            "#fbbf24"
        );

        const controleur = new AbortController();
        const timer = setTimeout(
            () => controleur.abort(),
            16000
        );

        let reponse;

        try {
            reponse = await fetch(LATENCY_ENDPOINT, {
                method: "POST",
                mode: "cors",
                credentials: "omit",
                headers: {
                    "X-Lab-Confirm": "START_LOCAL_LATENCY"
                },
                signal: controleur.signal
            });
        } finally {
            clearTimeout(timer);
        }

        if (!reponse.ok) {
            let detail = "HTTP " + reponse.status;

            try {
                const corps = await reponse.json();
                detail = corps.detail || detail;
            } catch (_) {
                // Reponse d'erreur non JSON.
            }

            throw new Error(detail);
        }

        const experience = await reponse.json();

        if (
            experience.status !== "started" ||
            experience.scenario !== "network_latency" ||
            experience.latency_ms !== 150
        ) {
            throw new Error(
                "Reponse de lancement inattendue."
            );
        }

        const id = experience.experiment_id || "inconnu";

        afficherStatutNetworkLatency(
            "Experience " + id.slice(0, 8) +
            " lancee. Surveillance de la restauration...",
            "#fbbf24"
        );

        let restaure = false;

        for (let tentative = 1; tentative <= 35; tentative++) {
            await attendreNetworkLatency(2000);

            try {
                const etat = await lireEtatNetworkLatency();

                const proxy =
                    etat.services &&
                    etat.services.toxiproxy;

                if (
                    etat.lab_status === "healthy" &&
                    etat.active_faults === 0 &&
                    proxy &&
                    proxy.status === "healthy"
                ) {
                    restaure = true;
                    break;
                }

            } catch (_) {
                // Nouvelle verification au prochain passage.
            }

            afficherStatutNetworkLatency(
                "Experience en cours : " +
                "verification du retour a la normale...",
                "#fbbf24"
            );
        }

        if (!restaure) {
            throw new Error(
                "Restauration non confirmee par la supervision."
            );
        }

        afficherStatutNetworkLatency(
            "Reseau retabli. Oracle et Toxiproxy Healthy. " +
            "Consulter le journal pour confirmer le watchdog.",
            "#34d399"
        );

    } catch (erreur) {
        afficherStatutNetworkLatency(
            "Echec ou resultat incertain : " +
            erreur.message +
            ". Verifier Toxiproxy et utiliser " +
            "arret_urgence.ps1 si necessaire.",
            "#f87171"
        );

    } finally {
        networkLatencyEnCours = false;
        bouton.removeAttribute("aria-busy");

        await verifierDisponibiliteNetworkLatency(true);
    }
}

function initialiserNetworkLatency() {
    const bouton = document.getElementById(
        "run-network-latency"
    );

    if (!bouton) return;

    bouton.addEventListener(
        "click",
        executerNetworkLatency
    );

    verifierDisponibiliteNetworkLatency();

    setInterval(() => {
        if (!networkLatencyEnCours) {
            verifierDisponibiliteNetworkLatency(true);
        }
    }, 15000);
}

document.addEventListener(
    "DOMContentLoaded",
    initialiserNetworkLatency
);


// ==========================================
// CHAOS CONTROL CENTER - DISCONNECTION UI
// ==========================================

const CCC_CONTROLS_URL =
    "http://127.0.0.1:8001/lab/experiment-controls";

const CCC_DISCONNECT_URL =
    "http://127.0.0.1:8001/lab/disconnection/start";

let cccDisconnectionEnCours = false;

async function lireAutorisationsCCC() {
    const controle = new AbortController();
    const timer = setTimeout(() => controle.abort(), 10000);

    try {
        const reponse = await fetch(CCC_CONTROLS_URL, {
            method: "GET",
            mode: "cors",
            credentials: "omit",
            cache: "no-store",
            signal: controle.signal
        });

        if (!reponse.ok) {
            throw new Error("Controls HTTP " + reponse.status);
        }

        return await reponse.json();
    } finally {
        clearTimeout(timer);
    }
}

function afficherStatutDisconnection(message, couleur = "#91a0b7") {
    const element = document.getElementById(
        "network-disconnection-status"
    );

    if (element) {
        element.textContent = message;
        element.style.color = couleur;
    }
}

async function verifierDisponibiliteDisconnection(silencieux = false) {
    const bouton = document.getElementById(
        "run-network-disconnection"
    );

    if (!bouton || cccDisconnectionEnCours) return;

    bouton.disabled = true;

    if (window.location.origin !== "http://127.0.0.1:5500") {
        afficherStatutDisconnection(
            "Controle disponible uniquement en local.",
            "#f87171"
        );
        return;
    }

    try {
        const [etat, droits] = await Promise.all([
            lireEtatNetworkLatency(),
            lireAutorisationsCCC()
        ]);

        if (
            etat.lab_status !== "healthy" ||
            !droits.network_disconnection_enabled ||
            droits.experiment_active
        ) {
            afficherStatutDisconnection(
                "Scenario indisponible ou experience active.",
                "#fbbf24"
            );
            return;
        }

        bouton.disabled = false;

        if (!silencieux) {
            afficherStatutDisconnection(
                "Pret : coupure 15 s, watchdog actif.",
                "#34d399"
            );
        }

    } catch (_) {
        afficherStatutDisconnection(
            "Verification FastAPI impossible.",
            "#f87171"
        );
    }
}

async function executerNetworkDisconnection() {
    if (cccDisconnectionEnCours) return;

    const bouton = document.getElementById(
        "run-network-disconnection"
    );

    if (!bouton || bouton.disabled) return;

    const confirmation = window.prompt(
        "NETWORK DISCONNECTION - LABORATOIRE LOCAL\n\n" +
        "Coupure temporaire de oracle-proxy.\n" +
        "Restauration automatique apres 15 secondes.\n" +
        "Emergency Stop reste disponible.\n\n" +
        "Tapez DECONNEXION pour confirmer :"
    );

    if (confirmation !== "DECONNEXION") {
        afficherStatutDisconnection(
            "Experience annulee : confirmation non fournie."
        );
        return;
    }

    cccDisconnectionEnCours = true;
    bouton.disabled = true;
    bouton.setAttribute("aria-busy", "true");

    try {
        const [etat, droits] = await Promise.all([
            lireEtatNetworkLatency(),
            lireAutorisationsCCC()
        ]);

        if (
            etat.lab_status !== "healthy" ||
            !droits.network_disconnection_enabled ||
            droits.experiment_active
        ) {
            throw new Error("Laboratoire non pret ou scenario interdit.");
        }

        afficherStatutDisconnection(
            "Demarrage watchdog et coupure du proxy...",
            "#fbbf24"
        );

        const controle = new AbortController();
        const timer = setTimeout(() => controle.abort(), 25000);

        let reponse;

        try {
            reponse = await fetch(CCC_DISCONNECT_URL, {
                method: "POST",
                mode: "cors",
                credentials: "omit",
                headers: {
                    "X-Lab-Confirm": "START_LOCAL_DISCONNECTION"
                },
                signal: controle.signal
            });
        } finally {
            clearTimeout(timer);
        }

        const resultat = await reponse.json();

        if (!reponse.ok) {
            throw new Error(
                resultat.detail || "HTTP " + reponse.status
            );
        }

        if (
            resultat.status !== "started" ||
            resultat.scenario !== "network_disconnection"
        ) {
            throw new Error("Reponse de lancement inattendue.");
        }

        afficherStatutDisconnection(
            "Coupure lancee. Attente de la restauration...",
            "#fbbf24"
        );

        let restaure = false;

        for (let i = 0; i < 35; i++) {
            await attendreNetworkLatency(2000);

            try {
                const [sante, controles] = await Promise.all([
                    lireEtatNetworkLatency(),
                    lireAutorisationsCCC()
                ]);

                if (
                    sante.lab_status === "healthy" &&
                    sante.active_faults === 0 &&
                    sante.services?.oracle?.status === "healthy" &&
                    sante.services?.toxiproxy?.status === "healthy" &&
                    controles.experiment_active === false
                ) {
                    restaure = true;
                    break;
                }
            } catch (_) {
                // Reessayer tant que le delai n'est pas atteint.
            }
        }

        if (!restaure) {
            throw new Error("Restauration non confirmee.");
        }

        afficherStatutDisconnection(
            "Reseau retabli : Oracle et Toxiproxy Healthy. " +
            "Verifier le journal watchdog.",
            "#34d399"
        );

    } catch (erreur) {
        afficherStatutDisconnection(
            "Resultat incertain : " + erreur.message +
            ". Verifier Toxiproxy ou utiliser Emergency Stop.",
            "#f87171"
        );

    } finally {
        cccDisconnectionEnCours = false;
        bouton.removeAttribute("aria-busy");
        await verifierDisponibiliteDisconnection(true);
    }
}

function initialiserNetworkDisconnection() {
    const bouton = document.getElementById(
        "run-network-disconnection"
    );

    if (!bouton) return;

    bouton.addEventListener(
        "click",
        executerNetworkDisconnection
    );

    verifierDisponibiliteDisconnection();

    // Actualiser aussi l'autorisation de Network Latency.
    verifierDisponibiliteNetworkLatency();

    setInterval(() => {
        if (!cccDisconnectionEnCours) {
            verifierDisponibiliteDisconnection(true);
        }
    }, 15000);
}

document.addEventListener(
    "DOMContentLoaded",
    initialiserNetworkDisconnection
);
