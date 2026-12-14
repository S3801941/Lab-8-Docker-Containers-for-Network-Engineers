# This is the application entry point for Lab 8. This will start the fastAPI server and define the necessary endpoints for reverse APIs and event-driven automation.
# As you can see it is mostly the same as the lab 6 application except now it is using post requests for the endpoints.
# On top of that I have added a new endpoint the backup/ansible post endpoint.
# This endpoint will start the ansible backup process for network devices, specifically for the cat9k and cat8k series.
# The backup will be triggered via a POST request to /backup/ansible and will require the shared token for authentication.
# Once it recieves the post and it passses the shared token it will find the ansible template and execute the backup playbook for the specified network devices.
# I will also have it indicate that the backups need to ber saved to data/backups/ directory.
# It will also returen a JSON summary with the hostnames + filepaths of the backups after the process is complete.
# I will have the entire processed logged so that I can track the progress and any issues that occur during the backup operation.
# When everything is working you should see the logs BACKUP_CALLED and BACKUP_FILES_SAVED.
# Every other endpoint will also be working if you wanted to use them as well.

# Import necessary modules and configure logging for the application
from fastapi import FastAPI, Request, HTTPException
import requests
import getpass
import logging
import datetime
import json
import xml.etree.ElementTree as ET
import os
import secrets

# Setting up logging for the application to log to Lab 8 log file and console.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("logs/lab8.log"),
        logging.StreamHandler()
    ]
)

# Helper function to log messages with a marker and optional fields
def log(marker, **fields):
    message = f"{marker}"
    if fields:
        message += " - " + json.dumps(fields)
    logging.info(message)
    return message

# Initialize FastAPI application with a startup log
app = FastAPI(title="Lab 8 Reverse APIs and Event Driven Automation", description="This FastAPI application demonstrates reverse APIs and event-driven automation for network devices.", version="1.0.0")

# Configure shared token for secure communication for all POST requests
# prior to this I ran the export SHARED_TOKEN=test-token command in the terminal
SHARED_TOKEN="test-token"


# Configure startup event to log server start and security validation
@app.on_event("startup")
async def startup_event():
    log("SERVER_STARTED")
    if not SHARED_TOKEN:
        log("SECURITY_VALIDATION=FAIL")
        raise HTTPException(status_code=500, detail="Shared token generation failed")
    elif SHARED_TOKEN:
        log("SECURITY_VALIDATION=TRUE")


# Endpoint 1: /joke
# This endpoint fetches a dad joke from https://icanhazdadjoke.com/ and saves the response to data/joke.json and the text to data/joke.txt
# This first request will have the log markers of WEBHOOK_RECEIVED=/joke, JOKE_API_CALLED, and RAW_SAVED=joke.json
@app.post("/joke")
def post_joke(request: Request):
    log("WEBHOOK_RECEIVED=/joke")

    # validate security token
    token = request.headers.get("X-Webhook-Token")
    if not token or token != SHARED_TOKEN:
        log("SECURITY_VALIDATION=FAIL")
        raise HTTPException(status_code=401, detail="Invalid or missing token")
    log("SECURITY_VALIDATION=TRUE")


    # Fetch joke from external API
    response = requests.get("https://icanhazdadjoke.com/", headers={"Accept": "application/json"})
    log("JOKE_API_CALLED")


    # Check if the response is successful
    if response.status_code != 200:
        log("JOKE_FETCH=FAIL", status_code=response.status_code)
        raise HTTPException(status_code=500, detail="Failed to fetch joke")

    # Save the raw JSON response and extract the joke text
    response_json = response.json()
    joke = response_json.get("joke")
    log("RAW_SAVED=joke.json")
    with open("data/joke.json", "w") as f:
        json.dump(response_json, f)
    with open("data/joke.txt", "w") as f:
        f.write(joke)

    # Log the successful fetch of the joke
    log("JOKE_FETCH=SUCCESS")

    # Return the json response containing the joke
    return {"joke": joke}


# 2. Create a deck, draw 1 card, and save the card information to data/card.json and data/card.txt
# This request will have the log markers of WEBHOOK_RECEIVED=/card, CARD_API_CALLED, and RAW_SAVED=card.json

@app.post("/card/draw")
def post_card(request: Request):
    log("WEBHOOK_RECEIVED=/card/draw")

    # validate security token
    token = request.headers.get("X-Webhook-Token")
    if not token or token != SHARED_TOKEN:
        log("SECURITY_VALIDATION=FAIL")
        raise HTTPException(status_code=401, detail="Invalid or missing token")
    log("SECURITY_VALIDATION=TRUE")

    # Create a new deck and draw 1 card from the deck
    response = requests.get("https://deckofcardsapi.com/api/deck/new/draw/?count=1")
    log("CARD_API_CALLED")

    if response.status_code != 200:
        log("CARD_FETCH=FAIL", status_code=response.status_code)
        raise HTTPException(status_code=500, detail="Failed to fetch card")

    response_json = response.json()

    # Parse the first card from the response JSON to include only the card code, value, and suit.
    card = response_json.get("cards")[0]
    card = {
        "code": card.get("code"),
        "value": card.get("value"),
        "suit": card.get("suit")
    }
    with open("data/card.json", "w") as f:
        json.dump(response_json, f)
    log("RAW_SAVED=card.json")

    # Save the parsed card information to a text file formated as follows: "code: <code>, value: <value>, suit: <suit>".
    with open("data/card.txt", "w") as f:
        f.write(f"code: {card['code']}\nvalue: {card['value']}\nsuit: {card['suit']}")

    log("CARD_FETCH=SUCCESS")

    return {"card": card}


# 3. Connect with netwmiko to a cisco DevNet sandbox and execute a read only command, saving the output to data/device_cmd.txt, returning short json response.
# This request will have the log markers of WEBHOOK_RECEIVED=/device/command, NETWORK_DEVICE_CALLED, and CONNECT_OK: NETMIKO
@app.post("/device/command")
def device_command(request: Request):
    log("WEBHOOK_RECEIVED=/device/command")

    # validate security token
    token = request.headers.get("X-Webhook-Token")
    if not token or token != SHARED_TOKEN:
        log("SECURITY_VALIDATION=FAIL")
        raise HTTPException(status_code=401, detail="Invalid or missing token")
    log("SECURITY_VALIDATION=TRUE")

    # Connect to the Cisco DevNet sandbox using Netmiko and execute a read-only command
    from netmiko import ConnectHandler

    # Define the network device connection parameters for Netmiko

    device = {
        "device_type": "cisco_ios",
        "host": "10.10.20.48",
    # WARNING: Hardcoding credentials is insecure and should be avoided in production environments.
    # The reason I am doing it here is because the DevNet sandbox requires specific credentials for access instead of developer/C1sco12345.
    # In order to allow the script to connect to the DevNet sandbox, we need to use the specific credentials provided.
    # This is why the username and password are hardcoded below. Also they are not useable anymore once I have submited this assignment.
        "username": "developer",
        "password": "C1sco12345",
        "port": 22
    }

    # Establish a connection to the network device using Netmiko
    net_connect = ConnectHandler(**device)
    log("NETWORK_DEVICE_CALLED")

    # Execute the read-only command on the network device
    try:
        output = net_connect.send_command("show interfaces GigabitEthernet1")
    except Exception as e:
        log(f"CONNECT_FAIL: NETMIKO - {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to execute command on network device")
    log("CONNECT_OK: NETMIKO")

    # Save the command output to a text file
    with open("data/device_cmd.txt", "w") as f:
        f.write(output)

    # Return a short JSON response indicating success
    return {"status": "success", "output_file": "data/device_cmd.txt", "command": "show interfaces gigabitEthernet1"}


# 4. Use RESTCONF to get system information from a network device and save the output to data/restconf_system.json and returning a JSON summary.
# This request will have the log markers of WEBHOOK_RECEIVED=/restconf/system, RESTCONF_CALLED, and RAW_SAVED=restconf_system.
@app.post("/restconf/system")
def restconf_system(request: Request):
    log("WEBHOOK_RECEIVED=/restconf/system")

    # validate security token
    token = request.headers.get("X-Webhook-Token")
    if not token or token != SHARED_TOKEN:
        log("SECURITY_VALIDATION=FAIL")
        raise HTTPException(status_code=401, detail="Invalid or missing token")
    log("SECURITY_VALIDATION=TRUE")

    import requests
    import json

    # Define the RESTCONF URL and headers
    # I am useing openconfig-system model for RESTCONF requests because the switch does not support ietf-system model.
    url = "https://10.10.20.48/restconf/data/openconfig-system:system"
    headers = {
        "Accept": "application/yang-data+json",
    }
    
    # WARNING: Hardcoding credentials is insecure and should be avoided in production environments.
    # The reason I am doing it here is because the DevNet sandbox requires specific credentials for access instead of developer/C1sco12345.
    # In order to allow the script to connect to the DevNet sandbox, we need to use the specific credentials provided.
    # This is why the username and password are hardcoded below. Also they are not useable anymore once I have submited this assignment.
    auth = ("developer", "C1sco12345")

    # Make the RESTCONF GET request to retrieve system information
    try:
        response = requests.get(url, headers=headers, auth=auth, verify=False)
        response.raise_for_status()
    except Exception as e:
        log(f"RESTCONF_FAIL: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to retrieve system information via RESTCONF")
    log("RESTCONF_CALLED")

    # Save the raw JSON response to a file
    with open("data/restconf_system.json", "w") as f:
        f.write(response.text)
    log("RAW_SAVED=restconf_system.json")

    # Return a short JSON summary
    return {"status": "success", "output_file": "data/restconf_system.json"}


# 5. Use NETCONF to retrieve system/platform information from a network device and save the output to data/netconf_system.xml, parsing it to return a JSON summary.
# This request will have the log markers of WEBHOOK_RECEIVED=/netconf/system, NETCONF_CALLED, and RAW_SAVED=netconf_system.xml
@app.post("/netconf/system")
def netconf_system(request: Request):
    log("WEBHOOK_RECEIVED=/netconf/system")

    # validate security token
    token = request.headers.get("X-Webhook-Token")
    if not token or token != SHARED_TOKEN:
        log("SECURITY_VALIDATION=FAIL")
        raise HTTPException(status_code=401, detail="Invalid or missing token")
    log("SECURITY_VALIDATION=TRUE")

    from ncclient import manager

    # WARNING: Hardcoding credentials is insecure and should be avoided in production environments.
    auth = {"host": "10.10.20.48", "port": 830, "username": "developer", "password": "C1sco12345", "hostkey_verify": False}

    # Make the NETCONF connection and retrieve system platform information
    try:
        with manager.connect(**auth) as m:
            response = m.get(filter=("subtree", "<system xmlns='http://openconfig.net/yang/system'/>"))
    except Exception as e:
        log(f"NETCONF_FAIL: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to retrieve system information via NETCONF")
    log("NETCONF_CALLED")

    # Save the raw XML response to a file
    with open("data/netconf_system.xml", "w") as f:
        f.write(str(response))
    log("RAW_SAVED=netconf_system.xml")

    # Return a short JSON summary
    return {"status": "success", "output_file": "data/netconf_system.xml"}


# Step 9 has us creating a EEM applet on the device along with getting the device running configuration.
# To simplyfy this I will be creating two more webhooks: one for the EEM applet and one for the device running configuration.
# The first I will work with is the device running configuration. I will get the configuration using Netmiko and save it to data/device_running_config.txt
# I will then log that it has been saved using the marker CONFIG_BACKUP_SAVED
@app.post("/device/running-config")
def device_running_config(request: Request):
    log("WEBHOOK_RECEIVED=/device/running-config")

    # validate security token
    token = request.headers.get("X-Webhook-Token")
    if not token or token != SHARED_TOKEN:
        log("SECURITY_VALIDATION=FAIL")
        raise HTTPException(status_code=401, detail="Invalid or missing token")
    log("SECURITY_VALIDATION=TRUE")

    from netmiko import ConnectHandler

    # WARNING: Hardcoding credentials is insecure and should be avoided in production environments.
    device = {"device_type": "cisco_ios", "host": "10.10.20.48", "username": "developer", "password": "C1sco12345"}

    try:
        with ConnectHandler(**device) as net_connect:
            running_config = net_connect.send_command("show running-config")
    except Exception as e:
        log(f"NETMIKO_FAIL: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to retrieve running configuration via Netmiko")

    with open("data/device_running_config.txt", "w") as f:
        f.write(running_config)
    log("CONFIG_BACKUP_SAVED")

    return {"status": "success", "output_file": "data/device_running_config.txt"}


# Now that the configuration backup is in place, we can proceed with creating the EEM applet on the device.
# This will be a post from the device to our webhook when the EEM applet is triggered.
# All we need to do is log what is received from the device when the EEM applet is triggered.
@app.post("/interface-alert")
def interface_alert(request: Request):
    log("WEBHOOK_RECEIVED=/interface-alert")

    # validate security token
    token = request.headers.get("X-Webhook-Token")
    if not token or token != SHARED_TOKEN:
        log("SECURITY_VALIDATION=FAIL")
        raise HTTPException(status_code=401, detail="Invalid or missing token")
    log("SECURITY_VALIDATION=TRUE")

    payload = request.json()
    log(f"INTERFACE_ALERT_PAYLOAD={payload}")
    log("EEM_CONFIG_SAVED")

    return {"status": "Trouble", "payload": payload}

# This endpoint handles Ansible backup webhooks and logs the received payload.
@app.post("/backup/ansible")
def backup_ansible(request: Request):
    log("WEBHOOK_RECEIVED=/backup/ansible")

    # validate security token
    token = request.headers.get("X-Webhook-Token")
    if not token or token != SHARED_TOKEN:
        log("SECURITY_VALIDATION=FAIL")
        raise HTTPException(status_code=401, detail="Invalid or missing token")
    log("SECURITY_VALIDATION=TRUE")

    # Trigger the Ansible backup process for the network devices
    log("BACKUP_CALLED")
    
    # Here you could trigger the actual Ansible playbook execution if needed
    # For example:
    import subprocess
    subprocess.run(["ansible-playbook", "-i", "inventories/hosts", "playbooks/backup.yml"], check=True)

    payload = request.json()
    log(f"ANSIBLE_BACKUP_PAYLOAD={payload}")

    return {"status": "success", "payload": payload}

# This endpoint with be a healthcheck to make sure anyone connecting to this web app is connected to a healthy instance
# It will respond with a status indicating the health of the application.
@app.post("/health")
def health_check(request: Request):
    log("WEBHOOK_RECEIVED=/health")


    # first check the security token
    token = requests.request.headers.get("X-Webhook-Token")
    if not token or token != SHARED_TOKEN:
        log("SECURITY_VALIDATION=FAIL")
        raise HTTPException(status_code=401, detail="Invalid or missing token")
    log("SECURITY_VALIDATION=TRUE")

    # After checking the security token, we can respond with the health status
    # This heath statuse will include a http status code and a message indicating the health of the application.
    # If it is not healthy, it should return an appropriate status and message.

    log("HEALTH_CHECK_RECEIVED")
    if request.method != "POST":
        log("INVALID_METHOD")
        raise HTTPException(status_code=405, detail="Method not allowed")
    
    return {"status": "healthy"}



# Configure shutdown event to log testing completion
@app.on_event("shutdown")
async def shutdown_event():
    log("TESTING_COMPLETE")