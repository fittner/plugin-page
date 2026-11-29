"""Konfiguration des Plugin-Services (Umgebungsvariablen aus der yml-Datei)."""

import os

CONF_APPLICATION_NAME = "PagePlugin"
CONF_PLUGIN_NAME = "PagePlugin"
CONF_PLUGIN_AUTHOR = os.getenv("PLUGIN_AUTHOR", "LeTTo Plugin Page")
CONF_PLUGIN_LICENSE = "OpenSource"
CONF_PLUGIN = "Page"
CONF_VERSION = "1.0"
CONF_INIT_JS = "initPluginPage"
CONF_CONFIG_JS = "configPluginPage"
CONF_HELPFILES = ["plugins/Page/Page.html"]
CONF_DETAILED_HELPFILE = "help/Page.html"
CONF_JSLIBS = ["plugins/Page/PageScript.js", "plugins/Page/PageConfigScript.js"]
CONF_WIDTH = 800
CONF_HEIGHT = 600

LETTO_SETUP_URI = os.getenv("letto_setup_uri", os.getenv("LETTO_SETUP_URI", "http://letto-setup.nw-letto:8096")).rstrip("/")
LETTO_SETUP_USER = "user"
LETTO_SETUP_PASSWORD = os.getenv("letto_user_user_password", os.getenv("LETTO_USER_USER_PASSWORD", ""))
PLUGIN_REGISTER_ON_READY = os.getenv("PLUGIN_REGISTER_ON_READY", "true").lower() == "true"
PLUGIN_REGISTER_RETRIES = int(os.getenv("PLUGIN_REGISTER_RETRIES", "30"))
PLUGIN_REGISTER_DELAY_SECONDS = float(os.getenv("PLUGIN_REGISTER_DELAY_SECONDS", "1.0"))
NW_LETTO_ADDRESS = os.getenv("network_letto_address", os.getenv("NETWORK_LETTO_ADDRESS", "PagePlugin"))
DOCKER_CONTAINER_NAME = os.getenv("docker_container_name", os.getenv("DOCKER_CONTAINER_NAME", "PagePlugin"))
LETTO_PLUGIN_URI_INTERN = os.getenv("letto_plugin_uri_intern", os.getenv(
    "LETTO_PLUGIN_URI_INTERN", f"http://{NW_LETTO_ADDRESS}.nw-letto:8080"))
LETTO_PLUGIN_URI_EXTERN = os.getenv("letto_plugin_uri_extern", os.getenv("LETTO_PLUGIN_URI_EXTERN", ""))
SETUP_ENDPOINT_REGISTER = "/config/auth/user/registerplugin"

# Der Servicepath muss in der nginx-Konfiguration auf den Container zeigen (proxy/pluginpage.conf)
SERVICEPATH = os.getenv("SERVICEPATH", "/pluginpage").rstrip("/")
RESOURCE_DIR = os.getenv("RESOURCE_DIR", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "resources"))
PLUGIN_DEV_UI = os.getenv("PLUGIN_DEV_UI", "false").lower() == "true"
CHECK_RATE_PER_MINUTE = int(os.getenv("PLUGIN_CHECK_RATE_PER_MINUTE", "40"))
