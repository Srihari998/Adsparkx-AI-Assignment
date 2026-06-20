import os
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

def create_billing_policy_pdf(output_path):
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    doc = SimpleDocTemplate(
        output_path,
        pagesize=letter,
        rightMargin=54,
        leftMargin=54,
        topMargin=54,
        bottomMargin=54
    )
    
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=24,
        leading=28,
        textColor=colors.HexColor('#1A365D'),
        spaceAfter=15
    )
    
    h1_style = ParagraphStyle(
        'DocH1',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=14,
        leading=18,
        textColor=colors.HexColor('#2B6CB0'),
        spaceBefore=12,
        spaceAfter=8,
        keepWithNext=True
    )
    
    body_style = ParagraphStyle(
        'DocBody',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=10,
        leading=14,
        textColor=colors.HexColor('#2D3748'),
        spaceAfter=8
    )
    
    bullet_style = ParagraphStyle(
        'DocBullet',
        parent=body_style,
        leftIndent=20,
        firstLineIndent=-10,
        spaceAfter=4
    )

    story = []
    
    story.append(Paragraph("CloudFlow Cloud Services", ParagraphStyle('Sub', parent=body_style, textColor=colors.HexColor('#718096'), fontSize=10, leading=12)))
    story.append(Paragraph("Official Billing & Financial SLA Policy Document", title_style))
    story.append(Spacer(1, 15))
    
    story.append(Paragraph("1. Subscription Tiers and Billing Cycles", h1_style))
    story.append(Paragraph(
        "CloudFlow provides web application hosting and managed DevOps services. Services are billed on a recurring monthly or annual subscription basis. The current active plans are:",
        body_style
    ))
    
    data = [
        ["Plan Name", "Monthly Rate", "Included Resources", "Support SLA"],
        ["Developer", "$29 / mo", "2 vCPU, 4GB RAM, 50GB SSD", "Standard (Next Business Day)"],
        ["Professional", "$99 / mo", "4 vCPU, 8GB RAM, 100GB SSD", "Priority (4-Hour Response)"],
        ["Enterprise", "$499 / mo", "Dedicated Hardware, 500GB SSD", "24/7 Phone & Email (1-Hour SLA)"]
    ]
    
    table = Table(data, colWidths=[100, 80, 180, 140])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#2B6CB0')),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('ALIGN', (0,0), (-1,-1), 'LEFT'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,0), 10),
        ('BOTTOMPADDING', (0,0), (-1,0), 6),
        ('TOPPADDING', (0,0), (-1,0), 6),
        ('BACKGROUND', (0,1), (-1,-1), colors.HexColor('#F7FAFC')),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#E2E8F0')),
        ('FONTNAME', (0,1), (-1,-1), 'Helvetica'),
        ('FONTSIZE', (0,1), (-1,-1), 9),
        ('BOTTOMPADDING', (0,1), (-1,-1), 5),
        ('TOPPADDING', (0,1), (-1,-1), 5),
    ]))
    story.append(table)
    story.append(Spacer(1, 12))
    
    story.append(Paragraph("2. Refund and Cancellation Rules", h1_style))
    story.append(Paragraph(
        "All subscription charges are processed automatically at the start of each billing period. CloudFlow policies regarding refunds and service termination include:",
        body_style
    ))
    story.append(Paragraph("&bull; <b>7-Day Trial Refund:</b> Customers on monthly subscriptions may cancel within 7 calendar days of their initial signup to receive a full refund of their first monthly charge.", bullet_style))
    story.append(Paragraph("&bull; <b>Annual Plans:</b> Annual subscribers are eligible for a prorated refund only if cancellation is requested within 30 days of the invoice date. A 10% administrative processing fee will be deducted.", bullet_style))
    story.append(Paragraph("&bull; <b>Non-Refundable Items:</b> Charges for bandwidth overages, dedicated GPU compute hours, and custom domain registrations are strictly non-refundable.", bullet_style))
    story.append(Paragraph("&bull; <b>Cancellation:</b> Customers can cancel their subscription at any time via the billing console. Services will remain active until the end of the current paid billing cycle.", bullet_style))
    story.append(Spacer(1, 10))
    
    story.append(Paragraph("3. Invoicing and Payment Disputes", h1_style))
    story.append(Paragraph(
        "Invoices are sent to the registered billing email address in PDF format. If a credit card transaction fails, CloudFlow will retry the charge 3 times over a 14-day grace period. During this grace period, service remains fully active. If payment is not secured after 14 days, the account is suspended.",
        body_style
    ))
    story.append(Paragraph(
        "<b>Important Dispute Rule:</b> Customers wishing to contest a charge must file a dispute ticket with the billing department within 60 days of the invoice date. Disputes filed after 60 days are invalid and charges will stand.",
        body_style
    ))
    story.append(Spacer(1, 10))
    
    story.append(Paragraph("4. Uptime SLA Credit Policy", h1_style))
    story.append(Paragraph(
        "CloudFlow provides a 99.9% uptime SLA guarantee on all hosting and database clusters. In the event of a service degradation, customers are entitled to request billing credits. Credit requests must be submitted within 30 days of the outage incident.",
        body_style
    ))
    
    sla_data = [
        ["Monthly Uptime Percentage", "Service Credit Percentage"],
        ["99.9% or higher", "0% (SLA met)"],
        ["99.0% to 99.89%", "10% of monthly subscription fee"],
        ["95.0% to 98.99%", "25% of monthly subscription fee"],
        ["Below 95.0%", "50% of monthly subscription fee"]
    ]
    
    sla_table = Table(sla_data, colWidths=[200, 200])
    sla_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#2D3748')),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('BOTTOMPADDING', (0,0), (-1,0), 6),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#CBD5E0')),
        ('BACKGROUND', (0,1), (-1,-1), colors.HexColor('#FFFDF5')),
        ('FONTSIZE', (0,0), (-1,-1), 9),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
    ]))
    story.append(sla_table)
    story.append(Spacer(1, 10))
    story.append(Paragraph(
        "SLA credits are applied to the next billing cycle's invoice. Credits are non-transferable, cannot be refunded as cash, and are capped at 50% of the total monthly charge.",
        body_style
    ))
    
    doc.build(story)
    print(f"Billing policy PDF successfully created at: {output_path}")

if __name__ == "__main__":
    create_billing_policy_pdf("data/cloudflow_billing_policy.pdf")

