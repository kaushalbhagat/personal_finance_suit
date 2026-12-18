import util.budget.services as services

if __name__ == "__main__":
    try:
        response = services.trigger_bank_sync()
        print(response)
    except Exception as e:
        print(f"Error: {e}")