
import re

def clean_text(text):
    text = text.lower()

    text = re.sub(
        r'\b(?:ord[- ]?\d+|order[- ]?\d+|purchase[- ]?\d{5,})',
        'orderid', text
    )

    text = re.sub(
        r'\b(inovice|involice|ionvoice|biol|bil|ibll|biull)\b',
        'bill', text
    )

    text = re.sub(
        r'\b(bvill|billl|invoicee)\b',
        'bill', text
    )

    text = re.sub(
        r'\b(bill|invoice)\s*#?\s*\d+\b',
        'invoiceid', text
    )

    text = re.sub(
        r'\binvoiceinv-?\d+\b',
        'invoiceid', text
    )

    text = re.sub(
        r'\b(invooce|invokce|invoicr|invoiced|bikll)\b',
        'bill', text
    )

    text = re.sub(
        r'\b(?:checkbill|thebill|billinv)\s*#?\s*-?\d+',
        'invoiceid', text
    )

    text = re.sub(
        r'\b(?:bill|invoice)\s*#?\s*\d+\b',
        'invoiceid', text
    )

    text = re.sub(r'[^\w\s]', '', text)
    text = re.sub(r'\s+', ' ', text).strip()

    return text
