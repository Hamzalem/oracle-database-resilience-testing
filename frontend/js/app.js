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

    if (!bouton || emergencyPoolStopPending) {
        return;
    }

    const confirmation = window.prompt(
        "ARRET D'URGENCE DU LABORATOIRE LOCAL\n\n" +
        "Cette action supprime les perturbations Toxiproxy " +
        "et reactive le proxy Oracle.\n" +
        "Demande aussi la liberation du pool Oracle.\n" +
        "Demande la restauration Oracle si Shutdown est actif.\n\n" +
        "Tapez ARRET pour confirmer :"
    );

    if (confirmation !== "ARRET") {
        afficherMessageEmergency(
            "Action annulee : confirmation non fournie.",
            "#fbbf24"
        );
        return;
    }

    emergencyPoolStopPending = true;
    poolEmergencyGeneration++;

    const elementsPool = obtenirElementsPool();

    if (elementsPool) {
        elementsPool.button.disabled = true;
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
            resultat.status === "recovery_requested" &&
            resultat.scenario === "oracle_shutdown" &&
            resultat.recovery_pending === true
        ) {

            afficherMessageEmergency(
                "Annulation Oracle demandee. " +
                "Recuperation en attente de confirmation.",
                "#fbbf24"
            );

            return;
        }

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
        emergencyPoolStopPending = false;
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

// Shared presentation only: does not grant permission or trigger requests.
function afficherMesuresExperience(element, titre, mesures, note = "") {
    if (!element) return;

    const heading = document.createElement("strong");
    heading.className = "experiment-result-heading";
    heading.textContent = titre;

    const items = mesures.map(([label, valeur, etat]) => {
        const item = document.createElement("div");
        item.className = "experiment-result-item";
        if (etat) item.dataset.state = etat;

        const nom = document.createElement("span");
        nom.textContent = label;

        const valeurElement = document.createElement("strong");
        valeurElement.textContent = valeur === undefined || valeur === null
            ? "Not reported"
            : String(valeur);

        item.append(nom, valeurElement);
        return item;
    });

    element.replaceChildren(heading, ...items);
    if (note) {
        const detail = document.createElement("p");
        detail.className = "experiment-result-note";
        detail.textContent = note;
        element.appendChild(detail);
    }
    element.hidden = false;
}

function debutObservationReseau(cle, donnees) {
    const observation = {
        id: typeof donnees.experiment_id === "string"
            ? donnees.experiment_id : null,
        limite: Number.isFinite(donnees.maximum_duration_s)
            ? donnees.maximum_duration_s : null,
        debut: performance.now()
    };
    afficherObservationReseau(cle, observation, "running");
    return observation;
}

function afficherObservationReseau(cle, observation, statut) {
    const element = document.getElementById(cle + "-result");
    const observe = statut === "observed";
    const running = statut === "running";
    const duree = observation && !running
        ? ((performance.now() - observation.debut) / 1000).toFixed(3) + " s"
        : null;

    afficherMesuresExperience(element, "Experiment observation", [
        ["Experiment ID", observation?.id],
        ["Status", running ? "Launch acknowledged" :
            observe ? "Healthy state observed" : "Outcome not confirmed",
            observe ? "success" : "warning"],
        ["Watchdog limit", observation?.limite != null
            ? observation.limite + " s" : null],
        ["Time since acknowledgement", duree],
        ["Supervision", observe ? "Healthy / no active faults" :
            "Not confirmed", observe ? "success" : "warning"]
    ], "Browser observation only. Verify the watchdog log for the final experiment outcome.");
}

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

    let observation = null;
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
        observation = debutObservationReseau("network-latency", experience);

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

        afficherObservationReseau("network-latency", observation, "observed");
        afficherStatutNetworkLatency(
            "Reseau retabli. Oracle et Toxiproxy Healthy. " +
            "Consulter le journal pour confirmer le watchdog.",
            "#34d399"
        );

    } catch (erreur) {
        afficherObservationReseau("network-latency", observation, "uncertain");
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

    let observation = null;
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

        observation = debutObservationReseau("network-disconnection", resultat);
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

        afficherObservationReseau("network-disconnection", observation, "observed");
        afficherStatutDisconnection(
            "Reseau retabli : Oracle et Toxiproxy Healthy. " +
            "Verifier le journal watchdog.",
            "#34d399"
        );

    } catch (erreur) {
        afficherObservationReseau("network-disconnection", observation, "uncertain");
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


// ==========================================
// CCC_TIMEOUT_UI_START
// CHAOS CONTROL CENTER - CONNECTION TIMEOUT
// ==========================================

const CCC_TIMEOUT_URL =
    "http://127.0.0.1:8001/lab/timeout/start";

let cccTimeoutEnCours = false;
let cccTimeoutVerification = false;
let cccTimeoutResultat = false;

function afficherStatutTimeout(
    message,
    couleur = "#91a0b7"
) {
    const element = document.getElementById(
        "connection-timeout-status"
    );

    if (element) {
        element.textContent = message;
        element.style.color = couleur;
    }
}

function timeoutAutorise(etat, droits) {
    return (
        etat.lab_status === "healthy" &&
        etat.active_faults === 0 &&
        etat.services?.oracle?.status === "healthy" &&
        etat.services?.toxiproxy?.status === "healthy" &&
        droits.network_timeout_enabled === true &&
        droits.emergency_stop_enabled === true &&
        droits.experiment_active === false
    );
}

async function verifierDisponibiliteTimeout(
    silencieux = false
) {
    const bouton = document.getElementById(
        "run-connection-timeout"
    );

    if (
        !bouton ||
        cccTimeoutEnCours ||
        cccTimeoutVerification
    ) {
        return;
    }

    bouton.disabled = true;

    if (
        window.location.origin !==
        "http://127.0.0.1:5500"
    ) {
        afficherStatutTimeout(
            "Disponible uniquement en laboratoire local.",
            "#f87171"
        );
        return;
    }

    cccTimeoutVerification = true;

    try {
        const [etat, droits] = await Promise.all([
            lireEtatNetworkLatency(),
            lireAutorisationsCCC()
        ]);

        if (!timeoutAutorise(etat, droits)) {
            if (!cccTimeoutResultat) {
                afficherStatutTimeout(
                    "Scenario indisponible ou experience active.",
                    "#fbbf24"
                );
            }

            return;
        }

        if (!cccTimeoutEnCours) {
            bouton.disabled = false;
        }

        if (!silencieux && !cccTimeoutResultat) {
            afficherStatutTimeout(
                "Pret : watchdog actif, restauration automatique.",
                "#34d399"
            );
        }

    } catch (_) {
        bouton.disabled = true;

        if (!cccTimeoutResultat) {
            afficherStatutTimeout(
                "Verification FastAPI impossible.",
                "#f87171"
            );
        }

    } finally {
        cccTimeoutVerification = false;
    }
}

async function executerConnectionTimeout() {
    if (
        cccTimeoutEnCours ||
        cccTimeoutVerification
    ) {
        return;
    }

    const bouton = document.getElementById(
        "run-connection-timeout"
    );

    if (!bouton || bouton.disabled) return;

    if (
        window.location.origin !==
        "http://127.0.0.1:5500"
    ) {
        return;
    }

    const confirmation = window.prompt(
        "CONNECTION TIMEOUT - LABORATOIRE LOCAL\n\n" +
        "Perturbation temporaire du proxy Oracle.\n" +
        "Watchdog et restauration automatique.\n" +
        "Emergency Stop reste disponible.\n\n" +
        "Tapez TIMEOUT pour confirmer :"
    );

    if (confirmation !== "TIMEOUT") {
        afficherStatutTimeout(
            "Experience annulee : confirmation non fournie."
        );

        return;
    }

    cccTimeoutEnCours = true;
    cccTimeoutResultat = false;

    bouton.disabled = true;
    bouton.setAttribute("aria-busy", "true");

    let identifiant = null;
    let observation = null;

    try {
        // Verification avant lancement

        const [etat, droits] = await Promise.all([
            lireEtatNetworkLatency(),
            lireAutorisationsCCC()
        ]);

        if (!timeoutAutorise(etat, droits)) {
            throw new Error(
                "Laboratoire non pret ou scenario interdit."
            );
        }

        afficherStatutTimeout(
            "Demarrage du watchdog et du timeout...",
            "#fbbf24"
        );

        const controle = new AbortController();

        const timer = setTimeout(
            () => controle.abort(),
            25000
        );

        let reponse;

        try {
            reponse = await fetch(CCC_TIMEOUT_URL, {
                method: "POST",
                mode: "cors",
                credentials: "omit",
                headers: {
                    "X-Lab-Confirm": "START_LOCAL_TIMEOUT"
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
            resultat.scenario !== "connection_timeout" ||
            !resultat.experiment_id
        ) {
            throw new Error(
                "Reponse de lancement inattendue."
            );
        }

        identifiant = resultat.experiment_id;
        observation = debutObservationReseau("connection-timeout", resultat);

        afficherStatutTimeout(
            "Timeout lance. Attente de la restauration...",
            "#fbbf24"
        );

        // Surveillance de la restauration

        let restaure = false;

        const echeance = Date.now() + 90000;

        while (Date.now() < echeance) {

            await attendreNetworkLatency(2000);

            try {
                const [sante, controles] =
                    await Promise.all([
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
                // Continuer la surveillance.
            }
        }

        if (!restaure) {
            throw new Error(
                "Restauration non confirmee."
            );
        }

        cccTimeoutResultat = true;

        afficherObservationReseau("connection-timeout", observation, "observed");
        afficherStatutTimeout(
            "Reseau retabli. Oracle et Toxiproxy Healthy. " +
            "Experience : " + identifiant.slice(0, 8) +
            ". Verifier le journal watchdog.",
            "#34d399"
        );

    } catch (erreur) {
        afficherObservationReseau("connection-timeout", observation, "uncertain");
        cccTimeoutResultat = true;

        afficherStatutTimeout(
            "Resultat non confirme : " +
            erreur.message +
            ". Verifier le laboratoire ou utiliser Emergency Stop.",
            "#f87171"
        );

        console.error(
            "Connection Timeout :",
            erreur
        );

    } finally {
        cccTimeoutEnCours = false;
        bouton.removeAttribute("aria-busy");

        await verifierDisponibiliteTimeout(true);
    }
}

function initialiserConnectionTimeout() {
    const bouton = document.getElementById(
        "run-connection-timeout"
    );

    if (!bouton) return;

    bouton.addEventListener(
        "click",
        executerConnectionTimeout
    );

    verifierDisponibiliteTimeout();

    setInterval(() => {
        if (!cccTimeoutEnCours) {
            verifierDisponibiliteTimeout(true);
        }
    }, 5000);
}

document.addEventListener(
    "DOMContentLoaded",
    initialiserConnectionTimeout
);

// CCC_TIMEOUT_UI_END

/* =========================================
   CONNECTION POOL SATURATION CONTROLLER
   ========================================= */

const POOL_STATUS_URL =
    "http://127.0.0.1:8001/lab/pool/status";

const POOL_START_URL =
    "http://127.0.0.1:8001/lab/pool/start";

const POOL_EXPECTED_SCENARIO =
    "connection_pool_saturation";

const POOL_CONFIRMATION_HEADER =
    "START_LOCAL_POOL";

const POOL_DOM_IDS = Object.freeze({
    card: "connection-pool-card",
    button: "run-connection-pool-saturation",
    status: "connection-pool-saturation-status",
    busy: "pool-busy",
    max: "pool-max",
    available: "pool-available",
    utilization: "pool-utilization",
    bar: "pool-utilization-bar",
    waitTimeout: "pool-wait-timeout",
    holdDuration: "pool-hold-duration",
    result: "pool-experiment-result"
});

let poolExperimentRunning = false;
let poolStatusRequestPending = false;
let poolMonitoringTimer = null;

function obtenirElementsPool() {

    const elements = {};

    for (const [cle, identifiant] of Object.entries(POOL_DOM_IDS)) {

        const element = document.getElementById(identifiant);

        if (!element) {
            return null;
        }

        elements[cle] = element;
    }

    return elements;
}

/* -----------------------------------------
   POOL STATUS READER
   ----------------------------------------- */

function validerEtatPool(donnees) {

    if (
        !donnees ||
        typeof donnees !== "object" ||
        Array.isArray(donnees)
    ) {
        throw new Error("Invalid pool status object");
    }

    if (donnees.scenario !== POOL_EXPECTED_SCENARIO) {
        throw new Error("Unexpected pool scenario");
    }

    const champsNumeriques = [
        "pool_min",
        "pool_max",
        "pool_opened",
        "pool_busy",
        "wait_timeout_ms",
        "hold_seconds"
    ];

    for (const champ of champsNumeriques) {

        if (
            !Number.isSafeInteger(donnees[champ]) ||
            donnees[champ] < 0
        ) {
            throw new Error(
                "Invalid pool field: " + champ
            );
        }
    }

    if (
        donnees.pool_max === 0 ||
        donnees.pool_min > donnees.pool_max ||
        donnees.pool_opened > donnees.pool_max ||
        donnees.pool_busy > donnees.pool_opened ||
        donnees.wait_timeout_ms === 0 ||
        donnees.hold_seconds === 0
    ) {
        throw new Error("Inconsistent pool capacity");
    }

    if (
        typeof donnees.stop_requested !== "boolean" ||
        typeof donnees.execution_enabled !== "boolean"
    ) {
        throw new Error("Invalid pool safety flags");
    }

    return Object.freeze({
        scenario: donnees.scenario,
        pool_min: donnees.pool_min,
        pool_max: donnees.pool_max,
        pool_opened: donnees.pool_opened,
        pool_busy: donnees.pool_busy,
        wait_timeout_ms: donnees.wait_timeout_ms,
        hold_seconds: donnees.hold_seconds,
        stop_requested: donnees.stop_requested,
        execution_enabled: donnees.execution_enabled,
        pool_available:
            donnees.pool_max - donnees.pool_busy,
        utilization_pct:
            Math.round(
                donnees.pool_busy /
                donnees.pool_max * 100
            )
    });
}


async function lireEtatPool() {

    const controleur = new AbortController();

    const timer = setTimeout(
        () => controleur.abort(),
        10000
    );

    try {

        const reponse = await fetch(
            POOL_STATUS_URL,
            {
                method: "GET",
                cache: "no-store",
                signal: controleur.signal
            }
        );

        if (!reponse.ok) {
            throw new Error(
                "Pool status HTTP " + reponse.status
            );
        }

        const donnees = await reponse.json();

        return validerEtatPool(donnees);

    } finally {

        clearTimeout(timer);
    }
}

/* -----------------------------------------
   POOL DISPLAY FUNCTIONS
   ----------------------------------------- */

function afficherStatutPool(
    message,
    couleur = "var(--muted)"
) {

    const element = document.getElementById(
        POOL_DOM_IDS.status
    );

    if (!element) {
        return;
    }

    element.textContent = message;
    element.style.color = couleur;
}


function afficherEtatPool(etat) {

    const elements = obtenirElementsPool();

    if (!elements) {
        throw new Error("Pool DOM elements missing");
    }

    const donnees = validerEtatPool(etat);

    elements.busy.textContent =
        String(donnees.pool_busy);

    elements.max.textContent =
        String(donnees.pool_max);

    elements.available.textContent =
        String(donnees.pool_available);

    elements.utilization.textContent =
        donnees.utilization_pct + "%";

    elements.waitTimeout.textContent =
        donnees.wait_timeout_ms + " ms";

    elements.holdDuration.textContent =
        donnees.hold_seconds + " s";

    elements.bar.max = 100;

    elements.bar.value =
        donnees.utilization_pct;

    if (donnees.utilization_pct === 100) {

        elements.bar.dataset.state = "saturated";

        elements.utilization.style.color =
            "var(--red)";

    } else if (donnees.utilization_pct >= 80) {

        elements.bar.dataset.state = "warning";

        elements.utilization.style.color =
            "var(--yellow)";

    } else {

        elements.bar.dataset.state = "normal";

        elements.utilization.style.color =
            "var(--green)";
    }

    return donnees;
}


function afficherPoolIndisponible() {

    const elements = obtenirElementsPool();

    if (elements) {

        for (const cle of [
            "busy",
            "max",
            "available",
            "utilization",
            "waitTimeout",
            "holdDuration"
        ]) {

            elements[cle].textContent = "--";
        }

        elements.utilization.style.color =
            "var(--muted)";

        elements.bar.removeAttribute("value");

        elements.bar.dataset.state = "unknown";

        elements.button.disabled = true;
    }

    afficherStatutPool(
        "Pool status unavailable.",
        "var(--red)"
    );
}

/* -----------------------------------------
   POOL MONITORING ENGINE
   ----------------------------------------- */

const POOL_MONITORING_INTERVAL_MS = 1000;

let poolMonitoringGeneration = 0;


async function actualiserEtatPool() {

    if (poolStatusRequestPending) {
        return null;
    }

    const elements = obtenirElementsPool();

    if (!elements) {

        const bouton = document.getElementById(
            POOL_DOM_IDS.button
        );

        if (bouton) {
            bouton.disabled = true;
        }

        return null;
    }

    const generation = poolMonitoringGeneration;
    const generationUI = poolUiGeneration;
    const generationEmergency = poolEmergencyGeneration;

    poolStatusRequestPending = true;

    // Conserver la derniere autorisation valide.
    // Ne desactiver que si une condition l'exige.
    if (lancementPoolBloque()) {
        elements.button.disabled = true;
    }

    try {

        const etat = await lireEtatPool();

        if (generation !== poolMonitoringGeneration) {
            return null;
        }

        afficherEtatPool(etat);

        if (
            etat.stop_requested ||
            etat.pool_busy !== 0 ||
            !etat.execution_enabled ||
            lancementPoolBloque()
        ) {
            elements.button.disabled = true;
        }

        // Pendant une experience, lire uniquement
        // les indicateurs du pool.

        if (poolLaunchPreparing || poolExperimentRunning) {
            return etat;
        }

        if (emergencyPoolStopPending) {

            afficherStatutPool(
                "Emergency Stop in progress.",
                "var(--yellow)"
            );

            return etat;
        }

        if (
            poolLaunchUncertain ||
            verrouPoolPersistantActif()
        ) {

            afficherStatutPool(
                "Safety lock active. Laboratory verification required.",
                "var(--red)"
            );

            return etat;
        }

        if (
            etat.stop_requested ||
            etat.pool_busy !== 0 ||
            !etat.execution_enabled ||
            lancementPoolBloque()
        ) {

            afficherStatutPool(
                "Pool launch unavailable.",
                "var(--yellow)"
            );

            return etat;
        }

        const [laboratoire, droits] = await Promise.all([
            lireEtatNetworkLatency(),
            lireAutorisationsCCC()
        ]);

        if (
            generation !== poolMonitoringGeneration ||
            generationUI !== poolUiGeneration ||
            generationEmergency !== poolEmergencyGeneration ||
            lancementPoolBloque()
        ) {
            elements.button.disabled = true;
            return etat;
        }

        const autorise = poolAutorise(
            laboratoire,
            droits,
            etat
        );

        elements.button.disabled = !autorise;

        if (autorise) {

            const dernier = poolLastExperimentResult
                ? "Last experiment: " +
                  poolLastExperimentResult.status.toUpperCase() +
                  ". "
                : "";

            afficherStatutPool(
                dernier + "Ready for controlled pool saturation.",
                "var(--green)"
            );

        } else {

            afficherStatutPool(
                "Safety conditions not satisfied.",
                "var(--yellow)"
            );
        }

        return etat;

    } catch (erreur) {

        if (generation === poolMonitoringGeneration) {

            const conserver =
                poolLaunchPreparing ||
                poolExperimentRunning ||
                emergencyPoolStopPending;

            const message = elements.status.textContent;
            const couleur = elements.status.style.color;

            afficherPoolIndisponible();

            if (conserver) {

                afficherStatutPool(message, couleur);

            } else if (
                poolLaunchUncertain ||
                verrouPoolPersistantActif()
            ) {

                afficherStatutPool(
                    "Safety lock active. Verification required.",
                    "var(--red)"
                );
            }
        }

        return null;

    } finally {

        poolStatusRequestPending = false;
    }
}


function demarrerMonitoringPool() {

    if (poolMonitoringTimer !== null) {
        return false;
    }

    if (!obtenirElementsPool()) {
        return false;
    }

    poolMonitoringGeneration++;

    poolMonitoringTimer = setInterval(() => {

        void actualiserEtatPool();

    }, POOL_MONITORING_INTERVAL_MS);

    void actualiserEtatPool();

    return true;
}


function arreterMonitoringPool() {

    poolMonitoringGeneration++;

    if (poolMonitoringTimer !== null) {

        clearInterval(poolMonitoringTimer);

        poolMonitoringTimer = null;
    }

    afficherPoolIndisponible();

    afficherStatutPool(
        "Pool monitoring stopped.",
        "var(--muted)"
    );
}


function initialiserMonitoringPool() {

    const elements = obtenirElementsPool();

    if (!elements) {

        const bouton = document.getElementById(
            POOL_DOM_IDS.button
        );

        if (bouton) {
            bouton.disabled = true;
        }

        return false;
    }

    elements.button.disabled = true;

    return demarrerMonitoringPool();
}

/* -----------------------------------------
   POOL MONITORING LIFECYCLE
   ----------------------------------------- */

document.addEventListener(
    "DOMContentLoaded",
    initialiserMonitoringPool,
    { once: true }
);

window.addEventListener(
    "pagehide",
    arreterMonitoringPool
);

window.addEventListener(
    "pageshow",
    function (evenement) {

        if (evenement.persisted) {

            initialiserMonitoringPool();
        }
    }
);

/* -----------------------------------------
   POOL LAUNCH AUTHORIZATION
   ----------------------------------------- */

const POOL_ALLOWED_ORIGIN =
    "http://127.0.0.1:5500";


function poolAutorise(laboratoire, droits, etat) {

    if (
        !laboratoire ||
        !droits ||
        !etat ||
        window.location.origin !== POOL_ALLOWED_ORIGIN ||
        poolExperimentRunning
    ) {
        return false;
    }

    let pool;

    try {

        pool = validerEtatPool(etat);

    } catch (_) {

        return false;
    }

    return (

        laboratoire.lab_status === "healthy" &&

        laboratoire.active_faults === 0 &&

        laboratoire.services?.oracle?.status
            === "healthy" &&

        laboratoire.services?.toxiproxy?.status
            === "healthy" &&

        droits.connection_pool_saturation_enabled
            === true &&

        droits.emergency_stop_enabled === true &&

        droits.experiment_active === false &&

        pool.execution_enabled === true &&

        pool.stop_requested === false &&

        pool.pool_busy === 0 &&

        pool.pool_min === 1 &&

        pool.pool_max === 5 &&

        pool.wait_timeout_ms === 3000 &&

        pool.hold_seconds === 8
    );
}


async function lirePreconditionsLancementPool() {

    if (
        window.location.origin !== POOL_ALLOWED_ORIGIN ||
        poolExperimentRunning
    ) {
        return null;
    }

    const [laboratoire, droits, pool] =
        await Promise.all([

            lireEtatNetworkLatency(),

            lireAutorisationsCCC(),

            lireEtatPool()
        ]);

    return Object.freeze({

        laboratoire,

        droits,

        pool,

        autorise: poolAutorise(
            laboratoire,
            droits,
            pool
        )
    });
}

/* -----------------------------------------
   POOL LAUNCH CONFIRMATION
   ----------------------------------------- */

function confirmerLancementPool() {

    if (
        window.location.origin !== POOL_ALLOWED_ORIGIN ||
        poolExperimentRunning
    ) {
        return false;
    }

    const confirmation = window.prompt(

        "CONNECTION POOL SATURATION - LABORATOIRE LOCAL\n\n" +

        "Cette experience occupe les cinq connexions Oracle.\n\n" +

        "Capacite maximale : 5 connexions.\n" +

        "Duree de maintien : 8 secondes.\n" +

        "Timeout acquisition : 3000 ms.\n\n" +

        "Les requetes applicatives peuvent temporairement echouer.\n" +

        "Emergency Stop reste disponible.\n" +

        "Les connexions seront liberees automatiquement.\n\n" +

        "Tapez POOL pour confirmer :"
    );

    return confirmation === "POOL";
}

/* -----------------------------------------
   POOL SECURE POST REQUEST
   ----------------------------------------- */

const POOL_START_TIMEOUT_MS = 45000;

let poolStartRequestPending = false;


async function envoyerRequeteSaturationPool() {

    if (
        window.location.origin !== POOL_ALLOWED_ORIGIN
    ) {
        throw new Error("Invalid laboratory origin");
    }

    if (poolExperimentRunning !== true) {

        throw new Error(
            "Pool launch not registered"
        );
    }

    if (poolStartRequestPending) {

        throw new Error(
            "Pool start request already pending"
        );
    }

    poolStartRequestPending = true;

    const controleur = new AbortController();

    const timer = setTimeout(
        () => controleur.abort(),
        POOL_START_TIMEOUT_MS
    );

    try {

        const reponse = await fetch(
            POOL_START_URL,
            {
                method: "POST",

                mode: "cors",

                credentials: "omit",

                cache: "no-store",

                redirect: "error",

                headers: {

                    "X-Lab-Confirm":
                        POOL_CONFIRMATION_HEADER
                },

                signal: controleur.signal
            }
        );

        if (!reponse.ok) {

            const erreur = new Error(
                "Pool start HTTP " + reponse.status
            );

            erreur.httpStatus = reponse.status;

            throw erreur;
        }

        const resultat = await reponse.json();

        if (
            !resultat ||
            typeof resultat !== "object" ||
            Array.isArray(resultat) ||
            resultat.scenario !== POOL_EXPECTED_SCENARIO
        ) {

            throw new Error(
                "Invalid pool experiment response"
            );
        }

        if (
            typeof resultat.experiment_id !== "string" ||
            !/^[a-f0-9]{32}$/.test(
                resultat.experiment_id
            )
        ) {

            throw new Error(
                "Invalid pool experiment identifier"
            );
        }

        if (
            ![
                "completed",
                "cancelled",
                "failed",
                "inconclusive"
            ].includes(resultat.status)
        ) {

            throw new Error(
                "Invalid pool experiment status"
            );
        }

        return resultat;

    } finally {

        clearTimeout(timer);

        poolStartRequestPending = false;
    }
}

/* -----------------------------------------
   POOL LAUNCH ORCHESTRATOR
   ----------------------------------------- */

let poolLaunchPreparing = false;
let poolLaunchUncertain = false;
let poolLastExperimentResult = null;


async function executerConnectionPoolSaturation() {

    if (
        window.location.origin !== POOL_ALLOWED_ORIGIN ||
        !POOL_LAUNCH_UI_ENABLED ||
        poolMonitoringTimer === null ||
        autresScenariosLocauxActifs() ||
        emergencyPoolStopPending ||
        verrouPoolPersistantActif() ||
        poolLaunchPreparing ||
        poolExperimentRunning ||
        poolStartRequestPending ||
        poolLaunchUncertain
    ) {
        return null;
    }

    const elements = obtenirElementsPool();

    if (!elements) {

        const bouton = document.getElementById(
            POOL_DOM_IDS.button
        );

        if (bouton) {
            bouton.disabled = true;
        }

        return null;
    }

    poolLaunchPreparing = true;
    poolUiGeneration++;

    elements.button.disabled = true;

    let postDemande = false;
    let jeton = null;

    const generationEmergency = poolEmergencyGeneration;
    const generationMonitoring = poolMonitoringGeneration;

    try {

        afficherStatutPool(
            "Checking laboratory safety conditions.",
            "var(--yellow)"
        );

        const preconditions =
            await lirePreconditionsLancementPool();

        if (
            !preconditions ||
            preconditions.autorise !== true
        ) {

            afficherStatutPool(
                "Pool experiment not authorized.",
                "var(--red)"
            );

            return null;
        }

        if (
            emergencyPoolStopPending ||
            generationEmergency !== poolEmergencyGeneration ||
            generationMonitoring !== poolMonitoringGeneration
        ) {

            afficherStatutPool(
                "Launch interrupted by Emergency Stop.",
                "var(--yellow)"
            );

            return null;
        }

        if (!confirmerLancementPool()) {

            afficherStatutPool(
                "Experiment cancelled before launch.",
                "var(--muted)"
            );

            return null;
        }

        afficherStatutPool(
            "Rechecking laboratory safety conditions.",
            "var(--yellow)"
        );

        const verificationFinale =
            await lirePreconditionsLancementPool();

        if (
            !verificationFinale ||
            verificationFinale.autorise !== true
        ) {

            afficherStatutPool(
                "Safety conditions changed. Launch refused.",
                "var(--red)"
            );

            return null;
        }

        if (
            !poolAutorise(
                verificationFinale.laboratoire,
                verificationFinale.droits,
                verificationFinale.pool
            ) ||
            emergencyPoolStopPending ||
            generationEmergency !== poolEmergencyGeneration ||
            generationMonitoring !== poolMonitoringGeneration ||
            autresScenariosLocauxActifs() ||
            verrouPoolPersistantActif() ||
            poolStartRequestPending ||
            poolLaunchUncertain
        ) {

            afficherStatutPool(
                "Final safety verification failed.",
                "var(--red)"
            );

            return null;
        }

        jeton = enregistrerVerrouPoolPersistant();

        poolExperimentRunning = true;

        poolLastExperimentResult = null;

        elements.result.hidden = true;

        afficherStatutPool(
            "Pool saturation experiment running.",
            "var(--yellow)"
        );

        postDemande = true;

        const resultat =
            await envoyerRequeteSaturationPool();

        validerRapportPool(resultat);

        poolLastExperimentResult = resultat;

        if (resultat.status === "completed") {

            afficherStatutPool(
                "Pool saturation experiment completed.",
                "var(--green)"
            );

        } else if (resultat.status === "cancelled") {

            afficherStatutPool(
                "Pool saturation experiment cancelled.",
                "var(--yellow)"
            );

        } else if (resultat.status === "inconclusive") {

            poolLaunchUncertain = true;

            afficherStatutPool(
                "Experiment inconclusive. Verification required.",
                "var(--yellow)"
            );

        } else {

            poolLaunchUncertain = true;

            afficherStatutPool(
                "Pool experiment failed. Verification required.",
                "var(--red)"
            );
        }

        afficherResultatPool(resultat);

        if (
            resultat.status === "completed" ||
            resultat.status === "cancelled"
        ) {

            if (!libererVerrouPoolPersistant(jeton)) {

                poolLaunchUncertain = true;

                afficherStatutPool(
                    "Result received. Safety lock requires verification.",
                    "var(--yellow)"
                );
            }
        }

        return resultat;

    } catch (erreur) {

        if (postDemande) {

            poolLaunchUncertain = true;

            afficherStatutPool(
                "Experiment state uncertain. Verify laboratory before restarting.",
                "var(--red)"
            );

        } else {

            afficherStatutPool(
                "Unable to verify launch safety conditions.",
                "var(--red)"
            );
        }

        console.error(
            "Pool launch error:",
            erreur
        );

        return null;

    } finally {

        poolExperimentRunning = false;
        poolLaunchPreparing = false;

        // Le bouton reste verrouille pendant
        // cette phase d'integration.

        elements.button.disabled = true;
    }
}


/* -----------------------------------------
   POOL FINAL INTEGRATION
   ----------------------------------------- */

const POOL_LAUNCH_UI_ENABLED = true;

const POOL_PERSISTENT_LOCK_KEY =
    "ccc.pool.safety-lock.v1";

let emergencyPoolStopPending = false;
let poolEmergencyGeneration = 0;


function verrouPoolPersistantActif() {

    try {

        return localStorage.getItem(
            POOL_PERSISTENT_LOCK_KEY
        ) !== null;

    } catch (_) {

        return true;
    }
}


function enregistrerVerrouPoolPersistant() {

    if (verrouPoolPersistantActif()) {

        throw new Error(
            "Persistent pool safety lock active"
        );
    }

    const jeton = crypto.randomUUID();

    localStorage.setItem(
        POOL_PERSISTENT_LOCK_KEY,
        jeton
    );

    if (
        localStorage.getItem(
            POOL_PERSISTENT_LOCK_KEY
        ) !== jeton
    ) {

        throw new Error(
            "Persistent pool safety lock not confirmed"
        );
    }

    return jeton;
}


function libererVerrouPoolPersistant(jeton) {

    try {

        if (
            !jeton ||
            localStorage.getItem(
                POOL_PERSISTENT_LOCK_KEY
            ) !== jeton
        ) {

            return false;
        }

        localStorage.removeItem(
            POOL_PERSISTENT_LOCK_KEY
        );

        return !verrouPoolPersistantActif();

    } catch (_) {

        return false;
    }
}


function afficherResultatPool(resultat) {

    const elements = obtenirElementsPool();

    if (!elements) {
        return false;
    }

    const rapport = validerRapportPool(resultat);

    const monitoring = rapport.monitoring;

    const acquises = rapport.results.filter(
        worker => worker.acquired
    ).length;

    const liberees = rapport.results.filter(
        worker => worker.acquired && worker.released
    ).length;

    const mesures = [
        ["Experiment ID", rapport.experiment_id],
        ["Status", rapport.status,
            rapport.status === "completed" ? "success" :
            rapport.status === "failed" ? "error" : "warning"],
        ["Duration", rapport.duration_s.toFixed(3) + " s"],
        ["Peak connections", monitoring.peak_busy + "/5"],
        ["Peak utilization", monitoring.peak_utilization_pct + "%"],
        ["Monitoring samples", monitoring.samples],
        ["Acquired connections", acquises + "/5"],
        ["Released connections", liberees + "/" + acquises],
        ["Busy after experiment", rapport.pool_busy_after],
        ["Saturation detected", monitoring.saturation_detected ? "Yes" : "No"],
        ["Monitoring errors", rapport.monitoring_errors.length]
    ];

    afficherMesuresExperience(elements.result, "Experiment report", mesures);

    return true;
}


function initialiserBoutonPool() {

    const elements = obtenirElementsPool();

    if (!elements) {
        return false;
    }

    elements.button.disabled = true;

    if (
        window.location.origin !== POOL_ALLOWED_ORIGIN
    ) {

        return false;
    }

    if (
        elements.button.dataset.poolHandler === "ready"
    ) {

        return true;
    }

    elements.button.addEventListener(
        "click",
        function () {

            if (
                !POOL_LAUNCH_UI_ENABLED ||
                elements.button.disabled ||
                emergencyPoolStopPending ||
                verrouPoolPersistantActif()
            ) {

                return;
            }

            void executerConnectionPoolSaturation();
        }
    );

    elements.button.dataset.poolHandler = "ready";

    return true;
}


document.addEventListener(
    "DOMContentLoaded",
    initialiserBoutonPool,
    {once: true}
);


/* -----------------------------------------
   POOL FINAL ACTIVATION HELPERS
   ----------------------------------------- */

let poolUiGeneration = 0;

function autresScenariosLocauxActifs() {

    return (
        networkLatencyEnCours ||
        cccDisconnectionEnCours ||
        cccTimeoutEnCours
    );
}

function lancementPoolBloque() {

    return (
        !POOL_LAUNCH_UI_ENABLED ||
        window.location.origin !== POOL_ALLOWED_ORIGIN ||
        poolMonitoringTimer === null ||
        poolLaunchPreparing ||
        poolExperimentRunning ||
        poolStartRequestPending ||
        poolLaunchUncertain ||
        emergencyPoolStopPending ||
        autresScenariosLocauxActifs() ||
        verrouPoolPersistantActif()
    );
}

function validerRapportPool(rapport) {

    function entier(valeur) {
        return Number.isSafeInteger(valeur) && valeur >= 0;
    }

    if (
        !rapport ||
        rapport.scenario !== POOL_EXPECTED_SCENARIO ||
        rapport.workers !== 5 ||
        rapport.pool_max_configured !== 5 ||
        rapport.hold_seconds_configured !== 8 ||
        !Number.isFinite(rapport.duration_s) ||
        rapport.duration_s < 0 ||
        !entier(rapport.pool_busy_after) ||
        rapport.pool_busy_after > 5 ||
        !Array.isArray(rapport.results) ||
        rapport.results.length !== 5 ||
        !Array.isArray(rapport.monitoring_errors)
    ) {
        throw new Error("Invalid pool report");
    }

    const monitoring = rapport.monitoring;

    if (
        !monitoring ||
        !entier(monitoring.samples) ||
        !entier(monitoring.peak_busy) ||
        monitoring.peak_busy > 5 ||
        !Number.isFinite(monitoring.peak_utilization_pct) ||
        monitoring.peak_utilization_pct < 0 ||
        monitoring.peak_utilization_pct > 100 ||
        typeof monitoring.saturation_detected !== "boolean"
    ) {
        throw new Error("Invalid monitoring report");
    }

    for (const worker of rapport.results) {

        if (
            !worker ||
            typeof worker.acquired !== "boolean" ||
            typeof worker.released !== "boolean" ||
            typeof worker.release_failed !== "boolean"
        ) {
            throw new Error("Invalid worker report");
        }
    }

    if (
        rapport.status === "completed" ||
        rapport.status === "cancelled"
    ) {

        if (
            rapport.pool_busy_after !== 0 ||
            rapport.monitoring_errors.length !== 0 ||
            rapport.results.some(
                worker =>
                    worker.release_failed ||
                    (worker.acquired && !worker.released)
            )
        ) {
            throw new Error("Pool restoration not confirmed");
        }
    }

    if (
        rapport.status === "completed" &&
        (
            monitoring.peak_busy !== 5 ||
            monitoring.saturation_detected !== true ||
            !rapport.results.every(
                worker => worker.acquired && worker.released
            )
        )
    ) {
        throw new Error("Pool saturation not confirmed");
    }

    return rapport;
}

window.addEventListener("storage", function (evenement) {

    if (
        evenement.key === POOL_PERSISTENT_LOCK_KEY ||
        evenement.key === null
    ) {

        const elements = obtenirElementsPool();

        if (elements) {
            elements.button.disabled = true;
        }

        void actualiserEtatPool();
    }
});


/* ==========================================
   ORACLE DATABASE SHUTDOWN - SUPERVISION
   ========================================== */


const SHUTDOWN_API = "http://127.0.0.1:8001";
const SHUTDOWN_UI_ENABLED = false;

const SHUTDOWN_STORAGE_KEY = "ccc.shutdown.experiment.v1";

let shutdownStatusPending = false;
let shutdownLaunching = false;


function afficherStatutShutdown(message, couleur) {

    const statut = document.getElementById(
        "oracle-shutdown-status"
    );

    if (!statut) return;

    statut.textContent = message;
    statut.style.color = couleur;
}


async function requeteShutdown(path, options = {}, timeout = 8000) {

    const controleur = new AbortController();

    const timer = setTimeout(
        () => controleur.abort(),
        timeout
    );

    try {

        const reponse = await fetch(SHUTDOWN_API + path, {
            mode: "cors",
            credentials: "omit",
            cache: "no-store",
            ...options,
            signal: controleur.signal
        });

        return {
            code: reponse.status,
            data: await reponse.json()
        };

    } finally {

        clearTimeout(timer);
    }
}


function lireSuiviShutdown() {

    const suivi = localStorage.getItem(
        SHUTDOWN_STORAGE_KEY
    );

    if (!suivi) return null;

    const objet = JSON.parse(suivi);

    if (
        objet.experiment_id !== null &&
        !/^[a-f0-9]{32}$/.test(objet.experiment_id)
    ) {
        throw new Error("Invalid stored experiment");
    }

    return objet;
}


function afficherRapportShutdown(rapport) {

    const element = document.getElementById(
        "oracle-shutdown-result"
    );

    if (!element) return;

    const secondes = valeur => Number.isFinite(valeur)
        ? valeur.toFixed(3) + " s" : null;

    const ouiNon = valeur => valeur === true ? "Yes" :
        valeur === false ? "No" : null;

    const champs = [
        ["Experiment ID", rapport.experiment_id],
        ["Status", rapport.status,
            rapport.status === "completed" && rapport.recovery_confirmed === true
                ? "success" : "warning"],
        ["Observed stopped period", secondes(rapport.outage_seconds_observed)],
        ["Watchdog recovery time", secondes(rapport.recovery_seconds)],
        ["Recovery confirmed", ouiNon(rapport.recovery_confirmed),
            rapport.recovery_confirmed === true ? "success" : "warning"],
        ["Rescue required", ouiNon(rapport.rescue_required),
            rapport.rescue_required === true ? "warning" : undefined]
    ];

    afficherMesuresExperience(element, "Experiment report", champs,
        "The stopped period is not the total application downtime.");
}


async function actualiserShutdown() {

    const bouton = document.getElementById(
        "run-oracle-shutdown"
    );

    if (!bouton || shutdownStatusPending || shutdownLaunching) {
        return;
    }

    bouton.disabled = true;

    if (window.location.origin !== "http://127.0.0.1:5500") {
        return;
    }

    shutdownStatusPending = true;

    try {

        const suivi = lireSuiviShutdown();

        const {code, data: etat} = await requeteShutdown(
            "/lab/shutdown/status"
        );

        if (
            code !== 200 ||
            etat.scenario !== "oracle_shutdown" ||
            typeof etat.experiment_active !== "boolean" ||
            typeof etat.execution_enabled !== "boolean"
        ) {
            throw new Error("Invalid controller status");
        }

        if (suivi) {

            if (!suivi.experiment_id) {

                afficherStatutShutdown(
                    "Launch uncertain. Manual verification required.",
                    "#fbbf24"
                );

                return;
            }

            const resultat = await requeteShutdown(
                "/lab/shutdown/report/" + suivi.experiment_id
            );

            if (resultat.code === 200) {

                const rapport = resultat.data;

                if (
                    rapport.experiment_id !== suivi.experiment_id ||
                    rapport.scenario !== "oracle_shutdown"
                ) {
                    throw new Error("Invalid report identity");
                }

                afficherRapportShutdown(rapport);

                if (
                    rapport.recovery_confirmed === true &&
                    rapport.safety_lock_active === false &&
                    etat.experiment_active === false
                ) {

                    localStorage.removeItem(SHUTDOWN_STORAGE_KEY);

                    afficherStatutShutdown(
                        "Recovery confirmed by experiment report.",
                        "#34d399"
                    );

                } else {

                    afficherStatutShutdown(
                        "Recovery not confirmed. Verification required.",
                        "#fbbf24"
                    );
                }

            } else if (resultat.code === 404) {

                afficherStatutShutdown(
                    etat.experiment_active
                        ? "Experiment or recovery in progress."
                        : "Report pending. Verification required.",
                    "#fbbf24"
                );

            } else {

                throw new Error("Report unavailable");
            }

            return;
        }

        if (etat.experiment_active) {

            afficherStatutShutdown(
                "Experiment or recovery pending.",
                "#fbbf24"
            );

            return;
        }

        if (!SHUTDOWN_UI_ENABLED || !etat.execution_enabled) {

            afficherStatutShutdown(
                "Disabled - safe mode (failure injection not authorized).",
                "#91a0b7"
            );

            return;
        }

        const droits = await requeteShutdown(
            "/lab/experiment-controls"
        );

        bouton.disabled = !(
            droits.code === 200 &&
            droits.data.oracle_shutdown_enabled === true &&
            droits.data.experiment_active === false &&
            droits.data.emergency_stop_enabled === true &&
            !emergencyPoolStopPending &&
            !shutdownLaunching &&
            !verrouPoolPersistantActif()
        );

        afficherStatutShutdown(
            bouton.disabled ? "Launch unavailable." : "Ready.",
            "#91a0b7"
        );

    } catch (erreur) {

        bouton.disabled = true;

        afficherStatutShutdown(
            "Controller or experiment status unavailable.",
            "#fb7185"
        );

    } finally {

        shutdownStatusPending = false;
    }
}


async function executerOracleShutdown() {

    const bouton = document.getElementById("run-oracle-shutdown");

    if (
        !SHUTDOWN_UI_ENABLED ||
        !bouton ||
        bouton.disabled ||
        shutdownLaunching ||
        emergencyPoolStopPending ||
        window.location.origin !== "http://127.0.0.1:5500"
    ) return;

    const confirmation = window.prompt(
        "ORACLE DATABASE SHUTDOWN - LOCAL LAB\n\n" +
        "Target: oracle-lab\n" +
        "Planned interruption: 12 seconds after shutdown.\n" +
        "Emergency Stop remains available.\n\n" +
        "Type SHUTDOWN to confirm:"
    );

    if (confirmation !== "SHUTDOWN") return;

    shutdownLaunching = true;
    bouton.disabled = true;

    const generation = poolEmergencyGeneration;

    try {

        const droits = await requeteShutdown(
            "/lab/experiment-controls"
        );

        const sante = await requeteShutdown("/lab/health");

        if (
            droits.code !== 200 ||
            droits.data.oracle_shutdown_enabled !== true ||
            droits.data.experiment_active !== false ||
            droits.data.emergency_stop_enabled !== true ||
            sante.code !== 200 ||
            sante.data.lab_status !== "healthy" ||
            sante.data.active_faults !== 0 ||
            emergencyPoolStopPending ||
            generation !== poolEmergencyGeneration ||
            verrouPoolPersistantActif() ||
            lireSuiviShutdown()
        ) {
            throw new Error("Launch conditions not satisfied");
        }

        localStorage.setItem(
            SHUTDOWN_STORAGE_KEY,
            JSON.stringify({experiment_id: null})
        );

        afficherStatutShutdown(
            "Submitting controlled experiment...",
            "#fbbf24"
        );

        const resultat = await requeteShutdown(
            "/lab/shutdown/start",
            {
                method: "POST",
                headers: {
                    "X-Lab-Confirm": "START_LOCAL_SHUTDOWN"
                }
            },
            120000
        );

        if (
            resultat.code !== 202 ||
            resultat.data.status !== "accepted" ||
            resultat.data.scenario !== "oracle_shutdown" ||
            !/^[a-f0-9]{32}$/.test(resultat.data.experiment_id)
        ) {
            throw new Error("Launch not confirmed");
        }

        localStorage.setItem(
            SHUTDOWN_STORAGE_KEY,
            JSON.stringify({
                experiment_id: resultat.data.experiment_id
            })
        );

        afficherStatutShutdown(
            "Experiment accepted. Monitoring recovery...",
            "#fbbf24"
        );

    } catch (erreur) {

        afficherStatutShutdown(
            "Launch refused or uncertain. Verify laboratory.",
            "#fb7185"
        );

    } finally {

        shutdownLaunching = false;

        actualiserShutdown();
    }
}


document.addEventListener("DOMContentLoaded", () => {

    const bouton = document.getElementById("run-oracle-shutdown");

    if (!bouton) return;

    bouton.addEventListener("click", executerOracleShutdown);

    actualiserShutdown();

    setInterval(actualiserShutdown, 3000);
});
