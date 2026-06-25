from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet


def generate_pdf(output_path, title, transcript, notes):

    pdf = SimpleDocTemplate(output_path)

    styles = getSampleStyleSheet()

    content = []

    content.append(Paragraph(title, styles["Title"]))
    content.append(Spacer(1, 12))

    content.append(Paragraph("Transcript", styles["Heading2"]))
    content.append(Paragraph(transcript, styles["BodyText"]))
    content.append(Spacer(1, 12))

    content.append(Paragraph("Notes", styles["Heading2"]))
    content.append(Paragraph(notes.replace("\n", "<br/>"), styles["BodyText"]))

    pdf.build(content)

    return output_path