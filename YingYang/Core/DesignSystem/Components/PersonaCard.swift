import SwiftUI

struct PersonaCard: View {
    @Environment(\.theme) private var theme

    let name: String
    let roleSubtitle: String
    let traits: [String]
    let sampleLine: String
    var isSelected: Bool = false
    var action: (() -> Void)? = nil

    var body: some View {
        let cardContent = DSCard(style: isSelected ? .elevated : .outlined) {
            HStack(alignment: .top) {
                VStack(alignment: .leading, spacing: theme.spacing.xxs) {
                    Text(name)
                        .font(theme.typography.sectionTitle)
                        .foregroundStyle(theme.colors.textPrimary)
                    Text(roleSubtitle)
                        .font(theme.typography.caption)
                        .foregroundStyle(theme.colors.textSecondary)
                }
                Spacer()
                if isSelected {
                    StatusPill(text: "Selected", icon: .check, tone: .active)
                }
            }

            HStack(spacing: theme.spacing.xs) {
                ForEach(traits, id: \.self) { trait in
                    StatusPill(text: trait, tone: .neutral)
                }
            }

            Text("“\(sampleLine)”")
                .font(theme.typography.caption)
                .foregroundStyle(theme.colors.textSecondary)
                .padding(theme.spacing.xs)
                .frame(maxWidth: .infinity, alignment: .leading)
                .background(theme.colors.surfaceSubtle)
                .clipShape(RoundedRectangle(cornerRadius: theme.radii.sm, style: .continuous))
        }
        .overlay(
            RoundedRectangle(cornerRadius: theme.radii.md, style: .continuous)
                .stroke(
                    isSelected ? theme.colors.actionPrimary : theme.colors.borderSubtle.opacity(0),
                    lineWidth: 2
                )
        )

        if let action {
            Button(action: action) {
                cardContent
            }
            .buttonStyle(.plain)
        } else {
            cardContent
        }
    }
}
