import httpx
import json


BASE_URL = "http://localhost:8000"


def main():

    client = httpx.Client(timeout=180)

    response = client.post(
        f"{BASE_URL}/api/eval/token",
        json={
            "city": "Bengaluru",
            "diet": "veg",
            "allergens": ["peanut"],
            "budget": 500
        }
    )

    response.raise_for_status()

    token = response.json()["token"]

    headers = {
        "Authorization": f"Bearer {token}"
    }

    print("Welcome to Twiggy Genie!")
    print("Type exit to quit.\n")

    while True:

        message = input("You: ").strip()

        if message.lower() == "exit":
            break

        if not message:
            continue

        with client.stream(
            "POST",
            f"{BASE_URL}/api/chat",
            headers=headers,
            json={"message": message}
        ) as response:

            response.raise_for_status()

            for line in response.iter_lines():

                if not line.startswith("data: "):
                    continue

                event = json.loads(line[6:])

                if event["type"] == "tool_call":
                    print(
                        "\n[Calling tool: "
                        + event["name"]
                        + "]"
                    )

                elif event["type"] == "text_delta":
                    print(
                        event["text"],
                        end="",
                        flush=True
                    )

                elif event["type"] == "message":
                    print(
                        "\n\nGenie:",
                        event["text"]
                    )

                elif event["type"] == "done":
                    print(
                        "\nMetrics:",
                        event["metrics"]
                    )

                elif event["type"] == "error":
                    print(
                        "\nError:",
                        event["message"]
                    )

        print()

    client.close()


if __name__ == "__main__":
    main()
