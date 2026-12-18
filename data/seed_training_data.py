"""Seed training examples for the valve-manufacturer email classifier.

Each entry is (text, category). These are synthetic but representative
examples used to bootstrap the model before real labeled emails exist.
Categories are tailored to a valve manufacturing business (Arcellor Controls).
"""

CATEGORIES = [
    "Product Inquiry / Quote Request",
    "Technical Support",
    "Order & Shipping",
    "Complaint / Warranty Claim",
    "Billing & Invoice",
    "Partnership / Vendor / Supplier",
    "Spam",
    "Other / General",
]

SEED_DATA = [
    # Product Inquiry / Quote Request
    ("Hi, we are looking for a quote on 50 units of 4-inch gate valves for our water treatment plant. Please send pricing and lead time.", "Product Inquiry / Quote Request"),
    ("Can you provide a datasheet and price for your stainless steel ball valves rated for 300 PSI?", "Product Inquiry / Quote Request"),
    ("We need a butterfly valve suitable for high temperature steam service. What options do you have and what's the cost?", "Product Inquiry / Quote Request"),
    ("Interested in bulk pricing for globe valves, size range 2-6 inches. Can you send a quotation?", "Product Inquiry / Quote Request"),
    ("Please quote for 20 pneumatic actuated control valves for an oil refinery project.", "Product Inquiry / Quote Request"),
    ("Do you manufacture check valves compliant with API 6D? Requesting specs and pricing.", "Product Inquiry / Quote Request"),
    ("We are evaluating vendors for a new pipeline project and would like your catalog and price list for industrial valves.", "Product Inquiry / Quote Request"),
    ("What is the minimum order quantity and price per unit for your 3-inch brass gate valves?", "Product Inquiry / Quote Request"),
    ("Requesting a formal quotation for knife gate valves for a wastewater application, 100 units.", "Product Inquiry / Quote Request"),
    ("Can you tell me if you have valves rated for cryogenic service and the associated cost?", "Product Inquiry / Quote Request"),

    # Technical Support
    ("Our technician is having trouble installing the actuator on the model GV-200 valve. Can someone walk us through the torque settings?", "Technical Support"),
    ("The control valve we purchased last month is not responding to the 4-20mA signal correctly. Need troubleshooting help.", "Technical Support"),
    ("Can you send the installation manual and maintenance schedule for the butterfly valve model BV-450?", "Technical Support"),
    ("We're getting a leak at the valve seat on unit serial #4521. What is the recommended fix?", "Technical Support"),
    ("What is the correct torque specification for tightening the bolts on your 6-inch gate valve flange?", "Technical Support"),
    ("Need technical drawings and CAD files for the ball valve model BV-100 for our piping design.", "Technical Support"),
    ("The pneumatic actuator is cycling slowly, is there a recommended air pressure range we should check?", "Technical Support"),
    ("Can your engineering team confirm the Cv value for the 3-inch globe valve under our operating conditions?", "Technical Support"),

    # Order & Shipping
    ("Checking on the status of our purchase order #PO-88213, placed two weeks ago. When will it ship?", "Order & Shipping"),
    ("Our shipment of valves was supposed to arrive yesterday but hasn't shown up. Can you provide tracking info?", "Order & Shipping"),
    ("We'd like to change the delivery address for order #45102 before it ships.", "Order & Shipping"),
    ("Please confirm the expected delivery date for our last order of ball valves.", "Order & Shipping"),
    ("Can you expedite shipping on order #77231? We have an urgent site deadline.", "Order & Shipping"),
    ("The packing list for our recent delivery is missing two items that were on the invoice. Please advise.", "Order & Shipping"),

    # Complaint / Warranty Claim
    ("The valve we received is damaged and leaking right out of the box. We would like a replacement under warranty.", "Complaint / Warranty Claim"),
    ("This is the third time this batch of valves has failed within 6 months. We are very unhappy with the quality.", "Complaint / Warranty Claim"),
    ("We'd like to file a warranty claim for valve serial #33489 which failed prematurely.", "Complaint / Warranty Claim"),
    ("Extremely disappointed with the delay and the poor condition of the products received. Requesting a refund.", "Complaint / Warranty Claim"),
    ("The coating on the valve body is peeling after just two months of use. Please advise on warranty coverage.", "Complaint / Warranty Claim"),

    # Billing & Invoice
    ("Could you please resend the invoice for order #65421? We can't locate the original copy.", "Billing & Invoice"),
    ("We noticed a discrepancy between the quoted price and the invoice amount. Can you clarify?", "Billing & Invoice"),
    ("Requesting a copy of the W-9 and bank details for processing payment on invoice #998.", "Billing & Invoice"),
    ("Payment for invoice #1123 has been sent via wire transfer, please confirm receipt.", "Billing & Invoice"),
    ("We'd like to set up a payment plan for our outstanding balance of $12,000.", "Billing & Invoice"),

    # Partnership / Vendor / Supplier
    ("We are a raw material supplier for stainless steel castings and would like to discuss a supply partnership.", "Partnership / Vendor / Supplier"),
    ("Our company distributes industrial valves across South East Asia, interested in becoming your authorized distributor.", "Partnership / Vendor / Supplier"),
    ("We'd like to explore a strategic partnership for co-developing smart valve actuators.", "Partnership / Vendor / Supplier"),
    ("Reaching out to introduce our logistics services for international shipping of your valve products.", "Partnership / Vendor / Supplier"),
    ("We represent a trading company in the Middle East and want to discuss exclusive distribution rights.", "Partnership / Vendor / Supplier"),

    # Spam
    ("CONGRATULATIONS! You've won a $1,000,000 lottery prize. Click here to claim now!!!", "Spam"),
    ("Buy cheap watches and replica products at unbeatable prices, click this link now.", "Spam"),
    ("Hot singles in your area want to meet you tonight, click to see profiles.", "Spam"),
    ("Increase your website traffic instantly with our SEO backlink package, limited time offer.", "Spam"),
    ("Your account has been suspended, verify your password immediately by clicking this link.", "Spam"),
    ("Earn $5000 a week working from home, no experience needed, sign up now.", "Spam"),
    ("FREE Viagra trial offer, click here to claim your free sample today.", "Spam"),

    # Other / General
    ("Hi, I'm a student researching industrial valve manufacturing for my thesis, could you share some general info?", "Other / General"),
    ("Just wanted to say thank you for the great service at the trade show last week.", "Other / General"),
    ("Are you hiring mechanical engineers? I'd like to submit my resume.", "Other / General"),
    ("Can you tell me your company's operating hours and holiday schedule?", "Other / General"),
    ("I read about your company in a trade magazine, could you send more info about your history?", "Other / General"),
    ("Unsubscribe me from this mailing list please.", "Other / General"),
]
