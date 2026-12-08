"""Bootstrap training phrases for the expense categoriser.

This is *training corpus*, not application data. It gives the classifier a
starting vocabulary so it works for a brand-new user. As a user adds or
corrects expenses, those labelled rows are added to the training set at
prediction time (see ExpenseCategorizer), so the model adapts per user.
"""

TRAINING_PHRASES = {
    "Food": [
        "swiggy order", "zomato dinner", "lunch at restaurant", "breakfast cafe",
        "grocery shopping", "bigbasket groceries", "vegetables and fruits",
        "milk and bread", "dominos pizza", "mcdonalds burger", "kfc chicken",
        "starbucks coffee", "tea and snacks", "biryani", "dinner with friends",
        "blinkit grocery", "zepto order", "dmart supermarket", "bakery cake",
        "street food chaat", "ice cream", "canteen lunch", "tiffin service",
        "restaurant bill", "food delivery", "snacks", "juice centre", "dhaba",
    ],
    "Travel": [
        "uber ride", "ola cab", "rapido bike taxi", "metro card recharge",
        "bus ticket", "train ticket irctc", "flight ticket", "petrol", "diesel fuel",
        "fuel pump", "auto rickshaw fare", "taxi fare", "toll plaza fastag",
        "parking fee", "makemytrip booking", "hotel booking", "goibibo",
        "airport cab", "redbus ticket", "bike service fuel", "cab to office",
        "local train pass", "vacation trip", "hotel stay", "car rental",
    ],
    "Shopping": [
        "amazon order", "flipkart purchase", "myntra clothes", "new shoes",
        "tshirt and jeans", "ajio fashion", "nykaa cosmetics", "mobile accessories",
        "headphones", "laptop bag", "furniture ikea", "home decor", "watch",
        "gift for friend", "electronics store", "croma purchase", "reliance trends",
        "sunglasses", "perfume", "kitchen appliances", "books bookstore",
        "mall shopping", "jewellery", "dress for party", "meesho order",
    ],
    "Bills": [
        "electricity bill", "water bill", "gas cylinder", "broadband internet bill",
        "mobile recharge jio", "airtel postpaid", "house rent", "monthly rent",
        "maintenance charges society", "insurance premium", "lic premium",
        "credit card bill", "emi payment", "loan emi", "dth recharge", "wifi bill",
        "property tax", "school fees", "tuition fees", "vodafone idea recharge",
        "lpg refill", "piped gas bill", "car insurance", "bank charges",
    ],
    "Healthcare": [
        "doctor consultation", "apollo pharmacy", "medicines", "medplus pharmacy",
        "hospital bill", "dental checkup", "eye test glasses", "lab test blood",
        "health checkup", "pharmeasy order", "physiotherapy", "clinic fees",
        "vaccination", "1mg medicines", "diagnostic centre", "x ray scan",
        "gym membership", "yoga class", "vitamins supplements", "ayurvedic treatment",
    ],
    "Entertainment": [
        "netflix subscription", "amazon prime video", "hotstar subscription",
        "spotify premium", "movie tickets pvr", "inox cinema", "bookmyshow",
        "concert tickets", "gaming steam", "playstation game", "youtube premium",
        "club night out", "bowling", "amusement park", "zee5 subscription",
        "sonyliv", "cricket match tickets", "comedy show", "arcade games",
        "sports event", "party with friends", "pub drinks", "ott subscription",
    ],
    "Other": [
        "miscellaneous", "donation charity", "temple offering", "pocket money",
        "stationery", "photocopy printing", "courier charges", "repair work",
        "laundry dry cleaning", "haircut salon", "pet food", "cash withdrawal atm",
        "membership fee", "wedding contribution", "plumber charges", "tailor",
    ],
}
