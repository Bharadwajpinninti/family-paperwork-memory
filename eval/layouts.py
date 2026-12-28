"""Made-up paper layouts. No real company or person is used.

{name} is replaced by a value. "|" pushes the rest to the right side of the page.
"#" makes a big title. "?" marks a line that is sometimes left out, so some papers
really do have missing details.

Layouts 0-2 of each type are for practice. Layouts 3-4 are only for the final test.
"""

LAYOUTS = {
    "bill": [
        """#{shop}
{item} BILL
Consumer No: {ref}|Bill Date: {purchase_date}
Name: {person}
Previous reading 4521|Present reading {units}
Energy charges|{sub}
Tax|{tax}
Total Amount Payable|{amount}
?Due Date|{due_date}
?{paid}
Helpline {phone}""",
        """#{shop}
Monthly statement for your {item} service
Account number|{ref}
Statement date|{purchase_date}
Billing period|01 to 30
Plan rental|{sub}
GST 18%|{tax}
AMOUNT DUE|{amount}
?Pay by|{due_date}
?Late fee of Rs. 100 applies after the pay by date
?{paid}""",
        """{shop}
{item} Bill cum Notice
Bill No. {ref}   Dated {purchase_date}
Customer: {person}
Usage charge|{sub}
Taxes and duties|{tax}
Net payable|{amount}
?Last date for payment: {due_date}
?{paid}
This is a computer generated bill""",
        """#TAX INVOICE
From: {shop}
Service: {item}
Customer ID {ref}|Generated on {purchase_date}
Current charges|{sub}
Taxes|{tax}
Balance brought forward|0.00
You need to pay {amount}
?on or before {due_date}
?{paid}
Questions? Call {phone}""",
        """Dear {person},
Your {item} bill is ready.
#{amount}
Customer {ref}
Bill generated|{purchase_date}
?Kindly settle within 15 days
Charges before tax|{sub}
Tax amount|{tax}
?{paid}
Thank you for choosing {shop}""",
    ],
    "receipt": [
        """#{shop}
Shop 14, Main Market   Ph {phone}
CASH RECEIPT
Receipt No {ref}|Date {purchase_date}
{item}|{sub}
Carry bag|10.00
GST|{tax}
TOTAL|{amount}
?{paid}
Thank you, visit again""",
        """#{shop}
Tax Invoice
Invoice No: {ref}
Invoice Date: {purchase_date}
Sold to: {person}
Description|Price
1 x {item}|{sub}
CGST + SGST|{tax}
Grand Total|{amount}
?Warranty: {months} from date of purchase
?{paid}""",
        """{shop}
Bill of sale {ref}
{purchase_date}
Item: {item}
Rate|{sub}
Tax|{tax}
Net amount|{amount}
?{paid}
Goods once sold will not be taken back""",
        """#CASH MEMO
{shop}
Memo {ref}|Dt. {purchase_date}
Particulars|Rs.
{item}|{sub}
Delivery and fitting|0.00
Taxes|{tax}
To pay|{amount}
?{paid}
E. & O. E.""",
        """Order {ref}
#Your order is complete
Ordered on {purchase_date}
{item}
Sold by {shop}
Item price {sub}
Tax {tax}
Order total {amount}
?This product has {months} manufacturer warranty
?{paid}""",
    ],
    "warranty": [
        """#WARRANTY CARD
{shop}
Product: {item}
Serial No: {ref}
Purchase date: {purchase_date}
Warranty period: {months}
Keep this card safe. Not valid for physical damage.""",
        """#{shop}
Certificate of Warranty
This {item} is covered for {months}
Date of purchase|{purchase_date}
Serial number|{ref}
?Warranty expires on|{expiry_date}
Customer care {phone}""",
        """Limited Warranty
Brand|{shop}
Model|{item}
S/N|{ref}
?Bought on|{purchase_date}
Coverage|{months} parts and labour
Dealer stamp and signature""",
        """#GUARANTEE CERTIFICATE
We, {shop}, guarantee your
{item}
against manufacturing defects for {months}.
Serial {ref}
?Date of sale {purchase_date}
Repairs at any service centre. Call {phone}""",
        """#Product Protection
{item}
by {shop}
Registered to {person}
Unit {ref}
Protection starts {purchase_date}
?Protection ends {expiry_date}
?Length of cover: {months}""",
    ],
    "insurance": [
        """#{shop}
{item} Policy Schedule
Policy No: {ref}
Insured: {person}
Policy start date|{purchase_date}
Policy end date|{expiry_date}
Sum insured|{big}
Total premium|{amount}
?{paid}""",
        """#{shop}
PREMIUM NOTICE
Policy number {ref}|Issue date {purchase_date}
Plan: {item}
Premium|{sub}
GST|{tax}
Total premium payable|{amount}
?Premium due date|{due_date}
?{paid}
Sum assured {big}""",
        """{shop}
Certificate of Insurance
Type of cover: {item}
Policyholder: {person}
Certificate {ref}
Issued on {purchase_date}
?Valid until {expiry_date}
Insured value {big}
Premium including tax {amount}
?{paid}""",
        """#{item}
Underwritten by {shop}
Period of cover
From {purchase_date}
To {expiry_date}
Cover up to {big}
Gross premium|{amount}
Policy ref {ref}
?{paid}""",
        """#RENEWAL REMINDER
{shop}
Dear {person}, it is time to renew your {item}.
Letter date {purchase_date}
Policy {ref}
Your cover: {big}
Renewal premium: {amount}
?Please renew before {due_date}
?{paid}""",
    ],
    "other": [
        """#{shop}
NOTICE
Date: {purchase_date}
Dear Parents,
The annual day function will be held in the main hall.
All students must wear their uniform.
Regards,
The Principal""",
        """#{shop}
Appointment slip
Visitor: {person}
Slip no {ref}
Date: {purchase_date}
Please arrive 15 minutes early and carry an ID card.""",
        """{shop}
Minutes of the meeting
Held on {purchase_date}
1. Lift repair was discussed.
2. Parking rules will be shared with members.
3. The garden will be cleaned every Sunday.
Secretary""",
        """#CERTIFICATE OF PARTICIPATION
{shop}
This is to certify that {person}
took part in the drawing competition
Awarded {purchase_date}
Coordinator""",
        """#{shop}
Library membership card
Member: {person}
Card {ref}
Joined {purchase_date}
Books may be kept for 14 days.
Please keep silence in the reading room.""",
    ],
}
