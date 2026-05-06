package com.lab.guacamole;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import org.apache.http.client.config.RequestConfig;
import org.apache.http.client.methods.CloseableHttpResponse;
import org.apache.http.client.methods.HttpGet;
import org.apache.http.impl.client.CloseableHttpClient;
import org.apache.http.impl.client.HttpClients;
import org.apache.http.util.EntityUtils;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.io.Closeable;
import java.io.IOException;

/**
 * REST client for HashiCorp Vault KV v2.
 *
 * Used by VaultAuthenticationProvider to fetch SSH/RDP credentials before
 * each connection via: GET /v1/{mount}/data/{path}
 */
public class VaultClient implements Closeable {

    private static final Logger log = LoggerFactory.getLogger(VaultClient.class);
    private static final int TIMEOUT_MS = 5000;

    private final String vaultAddr;
    private final String vaultToken;
    private final CloseableHttpClient httpClient;

    public VaultClient(String vaultAddr, String vaultToken) {
        if (vaultAddr == null || vaultAddr.isBlank())
            throw new IllegalArgumentException("vaultAddr must not be blank");
        if (vaultToken == null || vaultToken.isBlank())
            throw new IllegalArgumentException("vaultToken must not be blank");

        // Strip trailing slash to allow path construction like addr + "/v1/" + path
        this.vaultAddr  = vaultAddr.replaceAll("/+$", "");
        this.vaultToken = vaultToken;

        RequestConfig config = RequestConfig.custom()
            .setConnectTimeout(TIMEOUT_MS)
            .setSocketTimeout(TIMEOUT_MS)
            .build();

        this.httpClient = HttpClients.custom()
            .setDefaultRequestConfig(config)
            .build();

        log.info("VaultClient initialisé — addr={}, timeout={}ms", this.vaultAddr, TIMEOUT_MS);
    }

    /**
     * Reads a KV v2 secret. Returns the inner data object, e.g.:
     *   { "username": "opc", "private-key": "-----BEGIN OPENSSH..." }
     *
     * @param path full KV path, e.g. "secret/data/guacamole/vm-target"
     * @throws Exception if Vault is unreachable, the token is invalid, or
     *                   the secret does not exist
     */
    public JsonObject readSecret(String path) throws Exception {
        if (path == null || path.isBlank())
            throw new IllegalArgumentException("path must not be blank");

        String url = vaultAddr + "/v1/" + path;
        log.debug("Lecture du secret Vault — url={}", url);

        HttpGet request = new HttpGet(url);
        request.setHeader("X-Vault-Token", vaultToken);
        request.setHeader("Content-Type", "application/json");

        try (CloseableHttpResponse response = httpClient.execute(request)) {
            int status = response.getStatusLine().getStatusCode();
            log.debug("Réponse Vault — status={}, path={}", status, path);

            if (status == 403) {
                log.error("Vault: accès refusé (403) — path={}", path);
                throw new Exception(
                    "Vault: accès refusé (403) — vérifier vault-token dans guacamole.properties");
            }
            if (status == 404) {
                log.error("Vault: secret introuvable (404) — path={}", path);
                throw new Exception(
                    "Vault: secret introuvable (404) — chemin incorrect : " + path);
            }
            if (status != 200) {
                log.error("Vault: erreur HTTP inattendue — status={}, path={}", status, path);
                throw new Exception("Vault: erreur HTTP " + status);
            }

            String body = EntityUtils.toString(response.getEntity());
            JsonObject root = JsonParser.parseString(body).getAsJsonObject();

            // KV v2 wraps the user data under response → data → data
            JsonObject outer = root.getAsJsonObject("data");
            if (outer == null) {
                log.error("Vault: réponse malformée — champ 'data' absent, path={}", path);
                throw new Exception(
                    "Vault: réponse malformée — champ 'data' absent pour : " + path);
            }

            JsonObject inner = outer.getAsJsonObject("data");
            if (inner == null) {
                log.error("Vault: réponse malformée — champ 'data.data' absent, path={}", path);
                throw new Exception(
                    "Vault: réponse malformée — champ 'data.data' absent pour : " + path);
            }

            log.info("Secret Vault lu avec succès — path={}, champs={}", path, inner.keySet());
            return inner;
        }
    }

    @Override
    public void close() throws IOException {
        log.debug("Fermeture du VaultClient");
        httpClient.close();
    }
}
