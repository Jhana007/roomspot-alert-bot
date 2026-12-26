
from dotenv import load_dotenv
import requests
import json
import os
import time

load_dotenv()

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

def send_telegram_message(message):

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

    try:
        response = requests.post(
            url,
            data={
                "chat_id": CHAT_ID,
                "text": message
            },
            timeout=15
        )

        response.raise_for_status()

        result = response.json()

        if result.get("ok"):
            print("Telegram notification sent successfully!")
            return True

        print("Telegram API error:", result)
        return False

    except requests.RequestException as error:
        print("Could not send Telegram notification:", error)
        return False

def check_roomspot():

    # --------------------------------
    # 1. Roomspot API URL
    # --------------------------------

    URL = "https://studentenenschede-aanbodapi.zig365.nl/api/v1/actueel-aanbod?limit=60&locale=nl_NL&page=0&sort=%2BreactionData.aangepasteTotaleHuurprijs"

    # --------------------------------
    # 2. Request headers
    # --------------------------------

    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json"
    }

    # --------------------------------
    # 3. Your Roomspot filters
    # --------------------------------

    payload = {
        "filters": {
            "$and": [
                {
                    "$or": [
                        {"model.modelCategorie.id": {"$eq": "2"}},
                        # {"model.modelCategorie.id": {"$eq": "5"}},
                        {"model.modelCategorie.id": {"$eq": "1"}}
                    ]
                }
            ]
        },
        "hidden-filters": {
            "$and": [
                {"dwellingType.categorie": {"$eq": "woning"}},
                {"rentBuy": {"$eq": "Huur"}},
                {"isExtraAanbod": {"$eq": ""}},
                {"isWoningruil": {"$eq": ""}},
                {
                    "$and": [
                        {
                            "$or": [
                                {"street": {"$like": ""}},
                                {"houseNumber": {"$like": ""}},
                                {"houseNumberAddition": {"$like": ""}}
                            ]
                        },
                        {
                            "$or": [
                                {"street": {"$like": ""}},
                                {"houseNumber": {"$like": ""}},
                                {"houseNumberAddition": {"$like": ""}}
                            ]
                        }
                    ]
                }
            ]
        }
    }

    # --------------------------------
    # 4. File to remember seen listings
    # --------------------------------

    SEEN_FILE = "seen_listings.json"

    # --------------------------------
    # 5. Fetch listings from Roomspot
    # --------------------------------

    try:
        response = requests.post(
            URL,
            headers=headers,
            json=payload,
            timeout=30
        )

        response.raise_for_status()

        data = response.json()

        listings = data.get("data", [])

        print("Roomspot connection successful!")
        print("Total listings:", len(listings))

    except requests.RequestException as error:
        print("Error connecting to Roomspot:", error)
        raise SystemExit(1)

    except ValueError:
        print("Could not read the API response.")
        raise SystemExit(1)

    # --------------------------------
    # 6. Get IDs of current listings
    # --------------------------------

    current_ids = {
        str(listing["id"])
        for listing in listings
        if listing.get("id") is not None
    }

        # --------------------------------
    # 7. Check whether listings exist
    # --------------------------------

    if not current_ids:
        print("No listings received. Keeping previously saved IDs.")
        return

    # --------------------------------
    # 8. Compare with previous listings
    # --------------------------------

    if os.path.exists(SEEN_FILE):

        try:
            with open(SEEN_FILE, "r") as file:
                old_ids = set(json.load(file))

        except (json.JSONDecodeError, OSError):
            print("Could not read the saved listing IDs.")
            return

        new_ids = current_ids - old_ids

        if new_ids:
            print("\nNEW HOUSING FOUND!")

            # Start building one Telegram message
            message = "🏠 NEW ROOMSPOT HOUSING FOUND!\n\n"

            for listing in listings:

                if str(listing.get("id")) in new_ids:

                    address = " ".join(
                        str(listing.get(field) or "")
                        for field in [
                            "street",
                            "houseNumber",
                            "houseNumberAddition"
                        ]
                    ).strip()

                    rent = listing.get("totalRent", "Not available")

                    print("----------------------------")
                    print("ID:", listing["id"])
                    print("Address:", address or "Not available")
                    print("Rent:", rent)

                    message += (
                        f"ID: {listing['id']}\n"
                        f"Address: {address or 'Not available'}\n"
                        f"Rent: {rent}\n\n"
                    )

            # Send the notification
            sent = send_telegram_message(message)

            if not sent:
                print("IDs not updated. Will retry next check.")
                return

        else:
            print("\nNo new housing found.")

    else:
        # First run: establish a baseline
        print("\nFirst run! Saving existing listings without notification.")

    # --------------------------------
    # 9. Save current IDs
    # --------------------------------

    with open(SEEN_FILE, "w") as file:
        json.dump(sorted(current_ids), file, indent=4)

    print("\nListing IDs saved successfully.")

while True:
    check_roomspot()

    print("\nNext check in 5 minutes...\n")
    time.sleep(300)  # Wait for 5 minutes before the next check
