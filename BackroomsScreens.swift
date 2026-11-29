import SwiftUI

// MARK: - Root Entry (Gate: Screen 01 Setup -> Screen 02 Library)

struct BackroomsRootView: View {
    @State private var store = BackroomsStore()

    var body: some View {
        Group {
            if store.hasCompletedSetup {
                PersonaLibraryView(store: store)
            } else {
                PhoneSetupView(store: store)
            }
        }
        .preferredColorScheme(.dark)
        .fullScreenCover(item: $store.activeCall) { call in
            ActiveCountdownView(store: store, call: call)
        }
    }
}

// MARK: - Screen 01: Phone Setup (Option B — Hero Infinite Corridor Logo, Zero Splash Delay)

struct PhoneSetupView: View {
    @Bindable var store: BackroomsStore

    var body: some View {
        ZStack {
            BackroomsBackground()

            VStack(spacing: 0) {
                FootageHUDBar()

                VStack(alignment: .leading, spacing: 22) {
                    // Option B Hero Logo Lockup
                    HStack(spacing: 14) {
                        InfiniteCorridorLogo(size: 56)
                            .phosphorGlow()
                        VStack(alignment: .leading, spacing: 2) {
                            Text("BACKROOMS")
                                .font(BackroomsFont.tapeHero(38))
                                .foregroundStyle(BackroomsColor.textPrimary)
                                .phosphorGlow()
                            Text("SOCIAL EXIT SYSTEM // LVL 00")
                                .font(BackroomsFont.microTag)
                                .tracking(0.8)
                                .foregroundStyle(BackroomsColor.textAccent)
                        }
                    }

                    HUDPromptStrip(leftText: "REGISTER YOUR LINE TO ESCAPE", rightText: "STEP 1/1", rightColor: BackroomsColor.textMuted)

                    VStack(alignment: .leading, spacing: 8) {
                        Text("WHERE SHOULD WE CALL YOU?")
                            .font(BackroomsFont.headingLG)
                            .foregroundStyle(BackroomsColor.textPrimary)
                        Text("Enter your phone number once. When you are trapped in a room, your AI caller rings your real phone.")
                            .font(BackroomsFont.body)
                            .foregroundStyle(BackroomsColor.textSecondary)
                            .lineSpacing(4)
                    }

                    VStack(alignment: .leading, spacing: 8) {
                        Text("TARGET LINE // PHONE NUMBER")
                            .font(BackroomsFont.microTag)
                            .tracking(0.8)
                            .foregroundStyle(BackroomsColor.textAccent)

                        PhoneNumberInputRow(countryCode: $store.countryCode, phoneNumber: $store.phoneNumber)

                        Text("Used only for calls you schedule. Editable anytime in Settings.")
                            .font(BackroomsFont.body)
                            .foregroundStyle(BackroomsColor.textMuted)
                    }

                    Spacer()
                }
                .padding(.horizontal, BackroomsMetrics.spaceXL)
                .padding(.top, 28)

                VStack(spacing: 8) {
                    Button("[ CONTINUE → ]") {
                        store.hasCompletedSetup = true
                    }
                    .buttonStyle(BackroomsPrimaryButtonStyle())
                    .disabled(!store.isPhoneValid)

                    if !store.isPhoneValid {
                        Text("ENTER A VALID NUMBER TO CONTINUE")
                            .font(BackroomsFont.microTag)
                            .foregroundStyle(BackroomsColor.textMuted)
                    }
                }
                .padding(.horizontal, BackroomsMetrics.spaceXL)
                .padding(.bottom, 20)
            }
        }
    }
}

// MARK: - Screen 02: Persona Library (Main Hub — Demo Act 1 & Act 2)

struct PersonaLibraryView: View {
    @Bindable var store: BackroomsStore
    @State private var selectedForSchedule: Persona?
    @State private var editingPersona: Persona?
    @State private var showCreateNew = false
    @State private var showSettings = false

    var body: some View {
        NavigationStack {
            ZStack {
                BackroomsBackground()

                VStack(spacing: 0) {
                    FootageHUDBar()

                    // Compact Logo + Settings Top Bar
                    HStack {
                        HStack(spacing: 10) {
                            InfiniteCorridorLogo(size: 34)
                            Text("BACKROOMS")
                                .font(BackroomsFont.headingLG)
                                .foregroundStyle(BackroomsColor.textPrimary)
                                .phosphorGlow()
                        }
                        Spacer()
                        BackroomsSquareIconButton(systemImage: "gearshape") {
                            showSettings = true
                        }
                    }
                    .padding(.horizontal, BackroomsMetrics.spaceXL)
                    .padding(.vertical, 10)

                    ScrollView {
                        VStack(spacing: 10) {
                            HUDPromptStrip(leftText: "TAP CALLER TO ESCAPE ROOM", rightText: "LVL 00")

                            ForEach(Array(store.personas.enumerated()), id: \.element.id) { index, persona in
                                PersonaCardView(
                                    levelLabel: store.levelLabel(for: index),
                                    persona: persona,
                                    onTapCard: {
                                        selectedForSchedule = persona
                                    },
                                    onEdit: {
                                        editingPersona = persona
                                    },
                                    onDelete: {
                                        store.deletePersona(persona)
                                    }
                                )
                            }
                        }
                        .padding(.horizontal, BackroomsMetrics.spaceXL)
                        .padding(.top, 6)
                        .padding(.bottom, 16)
                    }

                    // Sticky Bottom CTA
                    VStack(spacing: 0) {
                        Rectangle()
                            .fill(BackroomsColor.borderDefault)
                            .frame(height: 1)
                        Button("[ + NEW CALLER ]") {
                            showCreateNew = true
                        }
                        .buttonStyle(BackroomsPrimaryButtonStyle())
                        .padding(.horizontal, BackroomsMetrics.spaceXL)
                        .padding(.top, 12)
                        .padding(.bottom, 20)
                    }
                    .background(BackroomsColor.bgCanvas)
                }
            }
            .toolbar(.hidden, for: .navigationBar)
            .navigationDestination(isPresented: $showCreateNew) {
                CallerEditorView(store: store, existing: nil)
            }
            .navigationDestination(item: $editingPersona) { persona in
                CallerEditorView(store: store, existing: persona)
            }
            .navigationDestination(isPresented: $showSettings) {
                SettingsView(store: store)
            }
            .sheet(item: $selectedForSchedule) { persona in
                ScheduleCallSheet(
                    store: store,
                    persona: persona,
                    levelLabel: store.levelLabel(for: store.personas.firstIndex(of: persona) ?? 0)
                )
                .presentationDetents([.medium, .fraction(0.62)])
                .presentationDragIndicator(.hidden)
                .presentationBackground(BackroomsColor.bgSurface)
            }
        }
    }
}

struct PersonaCardView: View {
    let levelLabel: String
    let persona: Persona
    let onTapCard: () -> Void
    let onEdit: () -> Void
    let onDelete: () -> Void

    var body: some View {
        Button(action: onTapCard) {
            VStack(alignment: .leading, spacing: 8) {
                HStack {
                    HStack(spacing: 8) {
                        Text(levelLabel)
                            .font(BackroomsFont.microTag)
                            .tracking(0.8)
                            .foregroundStyle(BackroomsColor.textAccent)
                        Text(persona.name.uppercased())
                            .font(BackroomsFont.headingMD)
                            .foregroundStyle(BackroomsColor.textPrimary)
                    }
                    Spacer()
                    Menu {
                        Button("Edit Caller", systemImage: "pencil", action: onEdit)
                        Button("Delete Caller", systemImage: "trash", role: .destructive, action: onDelete)
                    } label: {
                        Text("[...]")
                            .font(BackroomsFont.microTag)
                            .foregroundStyle(BackroomsColor.textMuted)
                            .padding(.vertical, 4)
                            .padding(.leading, 8)
                    }
                }

                Text("\"\(persona.motivation)\"")
                    .font(BackroomsFont.body)
                    .foregroundStyle(BackroomsColor.textSecondary)
                    .multilineTextAlignment(.leading)
                    .lineLimit(2)

                HStack {
                    Text(persona.voiceMetaTag)
                        .font(BackroomsFont.microTag)
                        .tracking(0.6)
                        .foregroundStyle(BackroomsColor.textPrimary)
                        .padding(.horizontal, 7)
                        .padding(.vertical, 3)
                        .background(BackroomsColor.bgElevated)
                        .overlay(Rectangle().stroke(BackroomsColor.borderDefault, lineWidth: 1))
                    Spacer()
                    Text("EXIT →")
                        .font(BackroomsFont.microTag)
                        .tracking(0.8)
                        .foregroundStyle(BackroomsColor.textExit)
                }
            }
            .padding(.horizontal, 16)
            .padding(.vertical, 12)
            .background(BackroomsColor.bgSurface)
            .overlay(
                RoundedRectangle(cornerRadius: BackroomsMetrics.radiusXS)
                    .stroke(BackroomsColor.borderDefault, lineWidth: BackroomsMetrics.strokeThin)
            )
        }
        .buttonStyle(.plain)
    }
}

// MARK: - Screen 03: Create / Edit Persona (Demo Act 1 — Horizontal Swipeable Urgent Voices)

struct CallerEditorView: View {
    @Bindable var store: BackroomsStore
    let existing: Persona?
    @Environment(\.dismiss) private var dismiss

    @State private var name: String = ""
    @State private var gender: CallerGender = .male
    @State private var age: CallerAge = .twenties
    @State private var voice: VoiceUrgency = .panicked
    @State private var motivation: String = ""

    private var isEditing: Bool { existing != nil }
    private var canSave: Bool {
        !name.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty &&
        !motivation.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
    }

    var body: some View {
        ZStack {
            BackroomsBackground()

            VStack(spacing: 0) {
                FootageHUDBar()

                // Nav Bar
                HStack {
                    BackroomsSquareIconButton(systemImage: "chevron.left") {
                        store.backend.stopVoicePreview()
                        dismiss()
                    }
                    Spacer()
                    Text(isEditing ? "EDIT CALLER" : "NEW CALLER // \(store.levelLabel(for: store.personas.count))")
                        .font(BackroomsFont.headingMD)
                        .foregroundStyle(BackroomsColor.textPrimary)
                        .phosphorGlow()
                    Spacer()
                    if let existing {
                        BackroomsSquareIconButton(systemImage: "trash") {
                            store.deletePersona(existing)
                            dismiss()
                        }
                    } else {
                        Color.clear.frame(width: 40, height: 40)
                    }
                }
                .padding(.horizontal, 20)
                .padding(.vertical, 8)

                ScrollView {
                    VStack(alignment: .leading, spacing: 16) {
                        // 1. Caller Name
                        VStack(alignment: .leading, spacing: 6) {
                            Text("CALLER NAME")
                                .font(BackroomsFont.microTag)
                                .tracking(0.8)
                                .foregroundStyle(BackroomsColor.textAccent)
                            TextField("e.g. Sam (Best Friend)", text: $name)
                                .font(BackroomsFont.labelBold)
                                .foregroundStyle(BackroomsColor.textPrimary)
                                .padding(.horizontal, 14)
                                .frame(height: 46)
                                .background(BackroomsColor.bgSurface)
                                .overlay(
                                    RoundedRectangle(cornerRadius: BackroomsMetrics.radiusXS)
                                        .stroke(BackroomsColor.borderStrong, lineWidth: BackroomsMetrics.strokeStrong)
                                )
                        }

                        // 2. Gender
                        VStack(alignment: .leading, spacing: 6) {
                            Text("GENDER")
                                .font(BackroomsFont.microTag)
                                .tracking(0.8)
                                .foregroundStyle(BackroomsColor.textSecondary)
                            HStack(spacing: 8) {
                                ForEach(CallerGender.allCases) { item in
                                    BackroomsChip(label: item.rawValue, isSelected: gender == item) {
                                        gender = item
                                    }
                                }
                            }
                        }

                        // 3. Age Group
                        VStack(alignment: .leading, spacing: 6) {
                            Text("AGE GROUP")
                                .font(BackroomsFont.microTag)
                                .tracking(0.8)
                                .foregroundStyle(BackroomsColor.textSecondary)
                            HStack(spacing: 8) {
                                ForEach(CallerAge.allCases) { item in
                                    BackroomsChip(label: item.rawValue, isSelected: age == item) {
                                        age = item
                                    }
                                }
                            }
                        }

                        // 4. Horizontal Scrollable Urgent/Panicked Voice Cards
                        VStack(alignment: .leading, spacing: 8) {
                            HStack {
                                Text("VOICE · TAP TO PREVIEW")
                                    .font(BackroomsFont.microTag)
                                    .tracking(0.8)
                                    .foregroundStyle(BackroomsColor.textSecondary)
                                Spacer()
                                Text("SWIPE →")
                                    .font(BackroomsFont.microTag)
                                    .tracking(0.8)
                                    .foregroundStyle(BackroomsColor.textAccent)
                            }

                            ScrollView(.horizontal, showsIndicators: false) {
                                LazyHStack(spacing: 10) {
                                    ForEach(VoiceUrgency.carouselOptions) { option in
                                        let isSelected = voice == option
                                        let isPlaying = store.playingVoicePreview == option
                                        VoicePreviewCard(
                                            voice: option,
                                            isSelected: isSelected,
                                            isPlaying: isPlaying,
                                            onSelect: { voice = option },
                                            onTogglePreview: {
                                                voice = option
                                                store.toggleVoicePreview(option, gender: gender, age: age)
                                            }
                                        )
                                    }
                                }
                            }
                        }

                        // 5. Motivation / Direction
                        VStack(alignment: .leading, spacing: 6) {
                            Text("MOTIVATION / DIRECTION")
                                .font(BackroomsFont.microTag)
                                .tracking(0.8)
                                .foregroundStyle(BackroomsColor.textSecondary)
                            TextEditor(text: $motivation)
                                .font(BackroomsFont.body)
                                .foregroundStyle(BackroomsColor.textPrimary)
                                .scrollContentBackground(.hidden)
                                .padding(10)
                                .frame(height: 96)
                                .background(BackroomsColor.bgSurface)
                                .overlay(
                                    RoundedRectangle(cornerRadius: BackroomsMetrics.radiusXS)
                                        .stroke(BackroomsColor.borderDefault, lineWidth: BackroomsMetrics.strokeThin)
                                )
                        }
                    }
                    .padding(.horizontal, BackroomsMetrics.spaceXL)
                    .padding(.top, 8)
                    .padding(.bottom, 16)
                }

                // Sticky Bottom Save
                VStack(spacing: 0) {
                    Rectangle().fill(BackroomsColor.borderDefault).frame(height: 1)
                    Button("[ SAVE CALLER ]") {
                        let updated = Persona(
                            id: existing?.id ?? UUID(),
                            name: name.trimmingCharacters(in: .whitespacesAndNewlines),
                            gender: gender,
                            age: age,
                            voice: voice,
                            motivation: motivation.trimmingCharacters(in: .whitespacesAndNewlines)
                        )
                        store.savePersona(updated)
                        store.backend.stopVoicePreview()
                        dismiss()
                    }
                    .buttonStyle(BackroomsPrimaryButtonStyle())
                    .disabled(!canSave)
                    .padding(.horizontal, BackroomsMetrics.spaceXL)
                    .padding(.top, 12)
                    .padding(.bottom, 20)
                }
                .background(BackroomsColor.bgCanvas)
            }
        }
        .toolbar(.hidden, for: .navigationBar)
        .onAppear {
            if let existing {
                name = existing.name
                gender = existing.gender
                age = existing.age
                voice = existing.voice
                motivation = existing.motivation
            }
        }
        .onDisappear {
            store.backend.stopVoicePreview()
        }
    }
}

struct VoicePreviewCard: View {
    let voice: VoiceUrgency
    let isSelected: Bool
    let isPlaying: Bool
    let onSelect: () -> Void
    let onTogglePreview: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack {
                Button(action: onTogglePreview) {
                    Image(systemName: isPlaying ? "stop.fill" : "play.fill")
                        .font(.system(size: 11, weight: .bold))
                        .foregroundStyle(isPlaying ? BackroomsColor.textOnAccent : BackroomsColor.textPrimary)
                        .frame(width: 30, height: 30)
                        .background(isPlaying ? BackroomsColor.bgAccent : BackroomsColor.bgElevated)
                        .overlay(
                            RoundedRectangle(cornerRadius: BackroomsMetrics.radiusXS)
                                .stroke(isPlaying ? BackroomsColor.borderStrong : BackroomsColor.borderDefault, lineWidth: 1)
                        )
                }
                Spacer()
                if isPlaying {
                    HStack(spacing: 3) {
                        ForEach(Array([8, 16, 11, 18, 9].enumerated()), id: \.offset) { _, h in
                            Rectangle()
                                .fill(BackroomsColor.bgAccent)
                                .frame(width: 3, height: CGFloat(h))
                        }
                    }
                }
            }

            VStack(alignment: .leading, spacing: 2) {
                Text(voice.rawValue)
                    .font(BackroomsFont.labelBold)
                    .foregroundStyle(isSelected ? BackroomsColor.textAccent : BackroomsColor.textPrimary)
                Text(isPlaying ? "PLAYING · 0:02" : voice.shortSubtitle)
                    .font(BackroomsFont.microTag)
                    .foregroundStyle(isPlaying ? BackroomsColor.textPrimary : BackroomsColor.textMuted)
            }
        }
        .padding(12)
        .frame(width: 144, height: 100, alignment: .leading)
        .background(isSelected ? BackroomsColor.bgElevated : BackroomsColor.bgSurface)
        .overlay(
            RoundedRectangle(cornerRadius: BackroomsMetrics.radiusXS)
                .stroke(isSelected ? BackroomsColor.borderStrong : BackroomsColor.borderDefault, lineWidth: isSelected ? BackroomsMetrics.strokeStrong : BackroomsMetrics.strokeThin)
        )
        .onTapGesture(perform: onSelect)
    }
}

// MARK: - Screen 04: Schedule Call Bottom Sheet (Demo Act 2 — 10S Stage Demo Preset)

struct ScheduleCallSheet: View {
    @Bindable var store: BackroomsStore
    let persona: Persona
    let levelLabel: String
    @Environment(\.dismiss) private var dismiss

    @State private var selectedDelay: CallDelay = .tenSeconds

    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            // Grabber
            HStack {
                Spacer()
                Rectangle()
                    .fill(BackroomsColor.bgAccent)
                    .frame(width: 44, height: 3)
                Spacer()
            }
            .padding(.top, 12)

            // Header
            HStack {
                Text("SCHEDULE EXIT CALL")
                    .font(BackroomsFont.tapeHero(28))
                    .foregroundStyle(BackroomsColor.textPrimary)
                    .phosphorGlow()
                Spacer()
                BackroomsSquareIconButton(systemImage: "xmark") { dismiss() }
            }

            // Read-Only Selected Caller Summary
            VStack(alignment: .leading, spacing: 6) {
                HStack {
                    HStack(spacing: 8) {
                        Text(levelLabel)
                            .font(BackroomsFont.microTag)
                            .foregroundStyle(BackroomsColor.textAccent)
                        Text(persona.name.uppercased())
                            .font(BackroomsFont.headingMD)
                            .foregroundStyle(BackroomsColor.textPrimary)
                    }
                    Spacer()
                    Text("\(persona.gender.rawValue) · \(persona.age.rawValue)")
                        .font(BackroomsFont.microTag)
                        .foregroundStyle(BackroomsColor.textMuted)
                }
                Text("\"\(persona.motivation)\"")
                    .font(BackroomsFont.body)
                    .foregroundStyle(BackroomsColor.textSecondary)
                    .lineLimit(2)
            }
            .padding(14)
            .background(BackroomsColor.bgCanvas)
            .overlay(Rectangle().stroke(BackroomsColor.borderDefault, lineWidth: 1))

            // Delay Grid
            VStack(alignment: .leading, spacing: 10) {
                Text("CALL ME IN")
                    .font(BackroomsFont.microTag)
                    .tracking(0.8)
                    .foregroundStyle(BackroomsColor.textAccent)

                HStack(spacing: 10) {
                    ForEach([CallDelay.tenSeconds, .oneMin, .fiveMin]) { d in
                        BackroomsChip(label: d.rawValue, isSelected: selectedDelay == d, height: 48) {
                            selectedDelay = d
                        }
                    }
                }
                HStack(spacing: 10) {
                    ForEach([CallDelay.fifteenMin, .thirtyMin]) { d in
                        BackroomsChip(label: d.rawValue, isSelected: selectedDelay == d, height: 48) {
                            selectedDelay = d
                        }
                    }
                    BackroomsChip(label: "CUSTOM", isSelected: false, height: 48) {
                        // Optional custom time sheet
                    }
                }

                if selectedDelay == .tenSeconds {
                    Text("★ 10S STAGE DEMO PRESET ARMED")
                        .font(BackroomsFont.microTag)
                        .tracking(0.8)
                        .foregroundStyle(BackroomsColor.textExit)
                }
            }

            Button("[ TRIGGER EXIT CALL ]") {
                let delay = selectedDelay.seconds
                dismiss()
                Task { @MainActor in
                    // Brief pause so the sheet finishes dismissing before presenting fullScreenCover
                    try? await Task.sleep(for: .milliseconds(320))
                    await store.triggerExitCall(persona: persona, delaySeconds: delay)
                }
            }
            .buttonStyle(BackroomsPrimaryButtonStyle())

            Spacer(minLength: 0)
        }
        .padding(.horizontal, BackroomsMetrics.spaceXL)
        .background(BackroomsColor.bgSurface)
        .overlay(alignment: .top) {
            Rectangle().fill(BackroomsColor.borderStrong).frame(height: 2)
        }
    }
}

// MARK: - Screen 05: Active Countdown (Peak Backrooms Found-Footage Moment)

struct ActiveCountdownView: View {
    @Bindable var store: BackroomsStore
    let call: ScheduledExitCall

    var body: some View {
        TimelineView(.periodic(from: .now, by: 0.25)) { context in
            let remaining = max(0, Int(ceil(call.fireDate.timeIntervalSince(context.date))))
            let progress = call.totalSeconds > 0 ? Double(remaining) / Double(call.totalSeconds) : 0

            ZStack {
                BackroomsBackground()

                VStack(spacing: 0) {
                    FootageHUDBar()

                    Spacer()

                    VStack(spacing: 22) {
                        // Viewfinder Frame
                        VStack(spacing: 18) {
                            HStack(spacing: 8) {
                                Circle()
                                    .fill(BackroomsColor.bgExit)
                                    .frame(width: 7, height: 7)
                                Text("EXIT SIGNAL ARMED")
                                    .font(BackroomsFont.microTag)
                                    .tracking(0.8)
                                    .foregroundStyle(BackroomsColor.textExit)
                            }
                            .padding(.horizontal, 12)
                            .padding(.vertical, 5)
                            .background(BackroomsColor.bgSurface)
                            .overlay(Rectangle().stroke(BackroomsColor.bgExit, lineWidth: 1))

                            InfiniteCorridorLogo(size: 84)
                                .phosphorGlow()

                            Text("\(call.persona.name.uppercased()) CALLING IN")
                                .font(BackroomsFont.microTag)
                                .tracking(0.8)
                                .foregroundStyle(BackroomsColor.textSecondary)

                            Text(formatMMSS(remaining))
                                .font(BackroomsFont.tapeHero(84))
                                .foregroundStyle(BackroomsColor.textAccent)
                                .monospacedDigit()
                                .phosphorGlow()

                            VHSSegmentedMeter(progress: progress)
                        }
                        .padding(.vertical, 26)
                        .padding(.horizontal, 20)
                        .frame(maxWidth: .infinity)
                        .overlay(
                            ViewfinderBrackets(cornerLength: 20)
                                .stroke(BackroomsColor.borderStrong, lineWidth: 1.8)
                        )

                        // Instruction HUD Box
                        VStack(alignment: .leading, spacing: 6) {
                            Text("< LOCK PHONE & PLACE ON TABLE")
                                .font(BackroomsFont.labelMedium)
                                .foregroundStyle(BackroomsColor.textPrimary)
                            Text("< ANSWER NORMALLY — AI TAKES OVER")
                                .font(BackroomsFont.body)
                                .foregroundStyle(BackroomsColor.textSecondary)
                        }
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .padding(16)
                        .background(BackroomsColor.bgSurface)
                        .overlay(Rectangle().stroke(BackroomsColor.borderDefault, lineWidth: 1))
                    }
                    .padding(.horizontal, BackroomsMetrics.spaceXL)

                    Spacer()

                    VStack(spacing: 8) {
                        Button("ABORT EXIT CALL") {
                            Task { await store.abortActiveCall() }
                        }
                        .buttonStyle(BackroomsAbortButtonStyle())

                        Text("PLANS CHANGED? CANCEL ANYTIME BEFORE RING")
                            .font(BackroomsFont.microTag)
                            .foregroundStyle(BackroomsColor.textMuted)
                    }
                    .padding(.horizontal, BackroomsMetrics.spaceXL)
                    .padding(.bottom, 20)
                }
            }
            .onChange(of: remaining) { _, newValue in
                if newValue == 0 {
                    // Vonage rings natively; dismiss countdown cleanly after ring handoff
                    DispatchQueue.main.asyncAfter(deadline: .now() + 1.5) {
                        store.activeCall = nil
                    }
                }
            }
        }
    }

    private func formatMMSS(_ totalSeconds: Int) -> String {
        String(format: "%02d:%02d", totalSeconds / 60, totalSeconds % 60)
    }
}

// MARK: - Screen 06: Settings (Clean Target Phone Update Only — No Vonage Box)

struct SettingsView: View {
    @Bindable var store: BackroomsStore
    @Environment(\.dismiss) private var dismiss

    @State private var draftCode: String = "+49"
    @State private var draftPhone: String = ""

    var body: some View {
        ZStack {
            BackroomsBackground()

            VStack(spacing: 0) {
                FootageHUDBar()

                HStack {
                    BackroomsSquareIconButton(systemImage: "chevron.left") { dismiss() }
                    Spacer()
                    Text("SETTINGS")
                        .font(BackroomsFont.headingMD)
                        .foregroundStyle(BackroomsColor.textPrimary)
                        .phosphorGlow()
                    Spacer()
                    Color.clear.frame(width: 40, height: 40)
                }
                .padding(.horizontal, 20)
                .padding(.vertical, 8)

                VStack(alignment: .leading, spacing: 20) {
                    HUDPromptStrip(leftText: "UPDATE TARGET LINE", rightText: "ACTIVE", rightColor: BackroomsColor.textExit)

                    VStack(alignment: .leading, spacing: 8) {
                        Text("TARGET PHONE NUMBER")
                            .font(BackroomsFont.microTag)
                            .tracking(0.8)
                            .foregroundStyle(BackroomsColor.textAccent)

                        PhoneNumberInputRow(countryCode: $draftCode, phoneNumber: $draftPhone)

                        Text("All scheduled AI calls will ring this number. Change anytime.")
                            .font(BackroomsFont.body)
                            .foregroundStyle(BackroomsColor.textSecondary)
                    }

                    Button("[ SAVE NUMBER ]") {
                        store.countryCode = draftCode
                        store.phoneNumber = draftPhone
                        dismiss()
                    }
                    .buttonStyle(BackroomsPrimaryButtonStyle())
                    .disabled(draftPhone.filter(\.isNumber).count < 7)

                    Spacer()
                }
                .padding(.horizontal, BackroomsMetrics.spaceXL)
                .padding(.top, 20)
            }
        }
        .toolbar(.hidden, for: .navigationBar)
        .onAppear {
            draftCode = store.countryCode
            draftPhone = store.phoneNumber
        }
    }
}

// MARK: - Shared Phone Number Row

struct PhoneNumberInputRow: View {
    @Binding var countryCode: String
    @Binding var phoneNumber: String

    var body: some View {
        HStack(spacing: 10) {
            Menu {
                ForEach(["+49", "+1", "+44", "+33", "+90", "+31"], id: \.self) { code in
                    Button(code) { countryCode = code }
                }
            } label: {
                HStack(spacing: 6) {
                    Text(countryCode)
                        .font(BackroomsFont.labelBold)
                        .foregroundStyle(BackroomsColor.textPrimary)
                    Image(systemName: "chevron.down")
                        .font(.system(size: 11, weight: .semibold))
                        .foregroundStyle(BackroomsColor.textSecondary)
                }
                .frame(width: 88, height: 52)
                .background(BackroomsColor.bgSurface)
                .overlay(
                    RoundedRectangle(cornerRadius: BackroomsMetrics.radiusXS)
                        .stroke(BackroomsColor.borderDefault, lineWidth: BackroomsMetrics.strokeThin)
                )
            }

            TextField("170 123 4567", text: $phoneNumber)
                .keyboardType(.phonePad)
                .font(BackroomsFont.labelBold)
                .foregroundStyle(BackroomsColor.textPrimary)
                .padding(.horizontal, 16)
                .frame(height: 52)
                .background(BackroomsColor.bgSurface)
                .overlay(
                    RoundedRectangle(cornerRadius: BackroomsMetrics.radiusXS)
                        .stroke(BackroomsColor.borderStrong, lineWidth: BackroomsMetrics.strokeStrong)
                )
        }
    }
}

#Preview {
    BackroomsRootView()
}
