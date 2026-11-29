import SwiftUI

struct DSTextField: View {
    @Environment(\.theme) private var theme

    let label: String
    let placeholder: String
    @Binding var text: String
    var prefix: String? = nil
    var keyboardType: UIKeyboardType = .default
    var helperText: String? = nil
    var errorText: String? = nil

    var body: some View {
        VStack(alignment: .leading, spacing: theme.spacing.xs) {
            Text(label)
                .font(theme.typography.caption)
                .foregroundStyle(theme.colors.textSecondary)

            HStack(spacing: theme.spacing.xs) {
                if let prefix {
                    Text(prefix)
                        .font(theme.typography.monoMetric)
                        .foregroundStyle(theme.colors.accentInfo)
                        .padding(.horizontal, theme.spacing.xs)
                        .padding(.vertical, theme.spacing.xxs)
                        .background(theme.colors.surfaceSubtle)
                        .clipShape(RoundedRectangle(cornerRadius: theme.radii.sm, style: .continuous))
                }

                TextField(placeholder, text: $text)
                    .keyboardType(keyboardType)
                    .font(theme.typography.body)
                    .foregroundStyle(theme.colors.textPrimary)
            }
            .padding(theme.spacing.sm)
            .background(theme.colors.bgSecondary)
            .overlay(
                RoundedRectangle(cornerRadius: theme.radii.md, style: .continuous)
                    .stroke(
                        errorText == nil ? theme.colors.borderSubtle : theme.colors.statusDanger,
                        lineWidth: 1
                    )
            )
            .clipShape(RoundedRectangle(cornerRadius: theme.radii.md, style: .continuous))

            if let errorText {
                Text(errorText)
                    .font(theme.typography.caption)
                    .foregroundStyle(theme.colors.statusDanger)
            } else if let helperText {
                Text(helperText)
                    .font(theme.typography.caption)
                    .foregroundStyle(theme.colors.textSecondary)
            }
        }
    }
}
