/* TrustOpen Education — WebRTC conference room. */
(function () {
    "use strict";

    const app = document.getElementById("conference-app");
    if (!app) return;

    const COURSE = app.dataset.course;
    const ROOM = app.dataset.room;
    const ROOM_ID = app.dataset.roomId;
    const DISPLAY = app.dataset.display || "Guest";
    const CSRF = app.dataset.csrf || "";

    const gridEl = document.getElementById("conf-grid");
    const membersEl = document.getElementById("conf-members");
    const statusEl = document.getElementById("conf-status");
    const countEl = document.getElementById("conf-count");
    const errorEl = document.getElementById("conf-error");
    const inviteEl = document.getElementById("invite-url");

    const btnCam = document.getElementById("btn-cam");
    const btnMic = document.getElementById("btn-mic");
    const btnScreen = document.getElementById("btn-screen");
    const btnLeave = document.getElementById("btn-leave");
    const btnCopy = document.getElementById("btn-copy");

    inviteEl.value = location.href;

    // ============================================================
    // State
    // ============================================================
    const state = {
        ws: null,
        localStream: null,
        screenStream: null,
        peers: {},         // channel_name -> { pc, display, tile }
        members: {},       // channel_name -> display (for the sidebar)
        localTile: null,
        camOn: true,
        micOn: true,
    };

    // ============================================================
    // Start
    // ============================================================
    (async function start() {
        try {
            state.localStream = await navigator.mediaDevices.getUserMedia({
                video: { width: { ideal: 1280 }, height: { ideal: 720 } },
                audio: { echoCancellation: true, noiseSuppression: true },
            });
        } catch (e) {
            showError(
                "Camera/microphone access was denied. Grant permission and reload."
            );
            return;
        }

        addLocalTile();
        await trackJoin();
        connectWS();

        window.addEventListener("beforeunload", trackLeave);
    })();

    // ============================================================
    // HTTP — record attendance in DB
    // ============================================================
    async function trackJoin() {
        try {
            await fetch(`/api/v1/services/video/${ROOM_ID}/join/`, {
                method: "POST",
                credentials: "same-origin",
                headers: { "Content-Type": "application/json", "X-CSRFToken": CSRF },
                body: "{}",
            });
        } catch (e) { /* non-fatal */ }
    }
    function trackLeave() {
        // Use sendBeacon so it survives page unload
        const url = `/api/v1/services/video/${ROOM_ID}/leave/`;
        const data = new Blob(["{}"], { type: "application/json" });
        if (navigator.sendBeacon) {
            navigator.sendBeacon(url, data);
        } else {
            fetch(url, {
                method: "POST", keepalive: true, credentials: "same-origin",
                headers: { "Content-Type": "application/json", "X-CSRFToken": CSRF },
                body: "{}",
            });
        }
    }

    // ============================================================
    // WebSocket
    // ============================================================
    function connectWS() {
        const proto = location.protocol === "https:" ? "wss" : "ws";
        const ws = new WebSocket(
            `${proto}://${location.host}/ws/conference/${COURSE}/${ROOM}/`
        );
        state.ws = ws;

        ws.addEventListener("open", () => {
            statusEl.textContent = "Connected";
            ws.send(JSON.stringify({
                type: "join", username: DISPLAY, display: DISPLAY,
            }));
        });

        ws.addEventListener("message", (ev) => {
            let msg;
            try { msg = JSON.parse(ev.data); }
            catch { return; }
            handleMessage(msg);
        });

        ws.addEventListener("close", () => {
            statusEl.textContent = "Disconnected";
            showError("The call was disconnected. Reload to rejoin.");
        });
    }

    function send(data) {
        if (state.ws && state.ws.readyState === WebSocket.OPEN) {
            state.ws.send(JSON.stringify(data));
        }
    }

    // ============================================================
    // Message handling
    // ============================================================
    async function handleMessage(msg) {
        switch (msg.type) {
            case "peers":
                // Newcomer initiates offers to all existing peers
                for (const p of msg.peers) {
                    state.members[p.channel_name] = p.display;
                    await startPeer(p.channel_name, p.display, /*initiate*/ true);
                }
                renderMembers();
                break;

            case "joined":
                // An existing peer is told a new peer joined — they wait for offer
                state.members[msg.channel_name] = msg.display;
                renderMembers();
                break;

            case "left":
                removePeer(msg.channel_name);
                break;

            case "renamed":
                if (state.members[msg.channel_name]) {
                    state.members[msg.channel_name] = msg.display;
                    renderMembers();
                }
                break;

            case "signal":
                await handleSignal(msg.from, msg.data);
                break;

            case "error":
                showError(msg.message);
                break;
        }
    }

    // ============================================================
    // Peer connection
    // ============================================================
    async function startPeer(peerId, display, initiate) {
        if (state.peers[peerId]) {
            // Already started (can happen if offer arrives before peers msg)
            if (initiate) {
                // We were told to initiate — but peer already exists; skip
            }
            return;
        }

        const pc = new RTCPeerConnection({
            iceServers: [
                { urls: "stun:stun.l.google.com:19302" },
                { urls: "stun:stun1.l.google.com:19302" },
            ],
        });

        // Local tracks
        for (const track of state.localStream.getTracks()) {
            pc.addTrack(track, state.localStream);
        }

        // If screen sharing is active, replace video sender
        if (state.screenStream) {
            const screenTrack = state.screenStream.getVideoTracks()[0];
            const sender = pc.getSenders().find(s => s.track?.kind === "video");
            if (sender && screenTrack) await sender.replaceTrack(screenTrack);
        }

        // ICE
        pc.onicecandidate = (e) => {
            if (e.candidate) {
                send({
                    type: "signal",
                    target: peerId,
                    data: { type: "ice", candidate: e.candidate },
                });
            }
        };

        // Remote tracks → tile
        pc.ontrack = (e) => {
            addRemoteTile(peerId, display, e.streams[0]);
        };

        pc.onconnectionstatechange = () => {
            if (["failed", "closed", "disconnected"].includes(pc.connectionState)) {
                // Give it a moment for transient disconnects
                setTimeout(() => {
                    if (pc.connectionState === "failed" ||
                        pc.connectionState === "closed") {
                        removePeer(peerId);
                    }
                }, 3000);
            }
        };

        state.peers[peerId] = { pc, display, tile: null };

        if (initiate) {
            const offer = await pc.createOffer();
            await pc.setLocalDescription(offer);
            send({
                type: "signal",
                target: peerId,
                data: { type: "offer", sdp: offer },
            });
        }
    }

    async function handleSignal(from, data) {
        let peer = state.peers[from];
        if (!peer) {
            // Received a signal from an unknown peer — create connection
            await startPeer(from, state.members[from] || "Peer", /*initiate*/ false);
            peer = state.peers[from];
            if (!peer) return;
        }

        const pc = peer.pc;

        try {
            if (data.type === "offer") {
                await pc.setRemoteDescription(new RTCSessionDescription(data.sdp));
                const answer = await pc.createAnswer();
                await pc.setLocalDescription(answer);
                send({
                    type: "signal",
                    target: from,
                    data: { type: "answer", sdp: answer },
                });
            } else if (data.type === "answer") {
                await pc.setRemoteDescription(new RTCSessionDescription(data.sdp));
            } else if (data.type === "ice") {
                await pc.addIceCandidate(new RTCIceCandidate(data.candidate));
            }
        } catch (e) {
            console.warn("signal error", e);
        }
    }

    function removePeer(peerId) {
        const peer = state.peers[peerId];
        if (peer) {
            try { peer.pc.close(); } catch (e) { }
            if (peer.tile) peer.tile.remove();
            delete state.peers[peerId];
        }
        delete state.members[peerId];
        renderMembers();
    }

    // ============================================================
    // Tiles
    // ============================================================
    function addLocalTile() {
        const tile = createTile("me", `${DISPLAY} (you)`, state.localStream);
        tile.classList.add("conf-tile--local");
        state.localTile = tile;
        gridEl.appendChild(tile);
    }

    function addRemoteTile(peerId, display, stream) {
        let peer = state.peers[peerId];
        if (!peer) {
            // Tile arrived before peer record — create a stub
            state.peers[peerId] = { pc: null, display, tile: null };
            peer = state.peers[peerId];
        }
        if (peer.tile) {
            peer.tile.querySelector("video").srcObject = stream;
            return;
        }
        const tile = createTile(peerId, display, stream);
        peer.tile = tile;
        gridEl.appendChild(tile);
        renderMembers();
    }

    function createTile(id, label, stream) {
        const tile = document.createElement("div");
        tile.className = "conf-tile";
        tile.dataset.peerId = id;

        const video = document.createElement("video");
        video.autoplay = true;
        video.playsInline = true;
        if (id === "me") video.muted = true;  // don't echo local audio
        video.srcObject = stream;

        const nameEl = document.createElement("div");
        nameEl.className = "conf-tile__name";
        nameEl.textContent = label;

        const muteEl = document.createElement("div");
        muteEl.className = "conf-tile__mute";
        muteEl.hidden = true;
        muteEl.textContent = "🔇";

        tile.appendChild(video);
        tile.appendChild(nameEl);
        tile.appendChild(muteEl);

        return tile;
    }

    // ============================================================
    // Member list
    // ============================================================
    function renderMembers() {
        const total = 1 + Object.keys(state.peers).length;
        countEl.textContent = total;

        membersEl.innerHTML = "";
        const meLi = document.createElement("li");
        meLi.className = "conf-member conf-member--me";
        meLi.textContent = `${DISPLAY} (you)`;
        membersEl.appendChild(meLi);

        for (const [peerId, display] of Object.entries(state.members)) {
            const li = document.createElement("li");
            li.className = "conf-member";
            li.textContent = display || "Peer";
            membersEl.appendChild(li);
        }
    }

    // ============================================================
    // Controls
    // ============================================================
    btnCam.addEventListener("click", async () => {
        const track = state.localStream.getVideoTracks()[0];
        if (!track) return;
        state.camOn = !state.camOn;
        track.enabled = state.camOn;
        btnCam.textContent = state.camOn ? "📷" : "🚫";
        btnCam.classList.toggle("conf-ctrl--off", !state.camOn);
    });

    btnMic.addEventListener("click", () => {
        const track = state.localStream.getAudioTracks()[0];
        if (!track) return;
        state.micOn = !state.micOn;
        track.enabled = state.micOn;
        btnMic.textContent = state.micOn ? "🎤" : "🔇";
        btnMic.classList.toggle("conf-ctrl--off", !state.micOn);
    });

    btnScreen.addEventListener("click", async () => {
        if (state.screenStream) {
            stopScreenShare();
            return;
        }
        try {
            const screen = await navigator.mediaDevices.getDisplayMedia({
                video: true,
            });
            state.screenStream = screen;
            const screenTrack = screen.getVideoTracks()[0];

            // Replace video sender in every peer connection
            for (const peer of Object.values(state.peers)) {
                if (!peer.pc) continue;
                const sender = peer.pc.getSenders().find(s => s.track?.kind === "video");
                if (sender) await sender.replaceTrack(screenTrack);
            }

            // Show screen in local tile
            const localVideo = state.localTile.querySelector("video");
            localVideo.srcObject = screen;
            state.localTile.classList.add("conf-tile--screenshare");
            btnScreen.textContent = "✕";

            screenTrack.onended = stopScreenShare;
        } catch (e) {
            // User cancelled or blocked
        }
    });

    function stopScreenShare() {
        if (state.screenStream) {
            state.screenStream.getTracks().forEach(t => t.stop());
            state.screenStream = null;
        }
        const localVideo = state.localTile.querySelector("video");
        localVideo.srcObject = state.localStream;
        state.localTile.classList.remove("conf-tile--screenshare");
        btnScreen.textContent = "🖥";

        // Restore webcam track in every peer connection
        const camTrack = state.localStream.getVideoTracks()[0];
        for (const peer of Object.values(state.peers)) {
            if (!peer.pc) continue;
            const sender = peer.pc.getSenders().find(s => s.track?.kind === "video");
            if (sender && camTrack) sender.replaceTrack(camTrack);
        }
    }

    btnLeave.addEventListener("click", () => {
        send({ type: "leave" });
        trackLeave();
        setTimeout(() => window.location.href = "/catalog/main/", 200);
    });

    btnCopy.addEventListener("click", () => {
        inviteEl.select();
        document.execCommand("copy");
        btnCopy.textContent = "✓";
        setTimeout(() => btnCopy.textContent = "Copy", 1500);
    });

    // ============================================================
    // Helpers
    // ============================================================
    function showError(msg) {
        errorEl.textContent = msg;
        errorEl.hidden = false;
    }
})();