import SwiftUI

struct ContentView: View {
    @ObservedObject var model: AppModel
    private let sites = ["SITE-Q", "SITE-L", "SITE-W", "SITE-H"]

    var body: some View {
        NavigationStack {
            VStack(spacing: 0) {
                Picker("站点", selection: $model.siteFilter) {
                    Text("全部站点").tag(String?.none)
                    ForEach(sites, id: \.self) { site in
                        Text(siteLabel(site)).tag(String?.some(site))
                    }
                }
                .pickerStyle(.segmented)
                .padding(.horizontal)
                .onChange(of: model.siteFilter) { _, _ in model.loadList() }
                if let error = model.loadError {
                    Text(error)
                        .font(.footnote)
                        .foregroundStyle(.red)
                        .padding(.horizontal)
                }
                if model.isLoading && model.visible.isEmpty {
                    ProgressView().padding()
                }
                List {
                    ForEach(model.visible) { pickup in
                        NavigationLink {
                            PickupDetailView(model: model, pickup: pickup)
                        } label: {
                            PickupRow(pickup: pickup)
                        }
                        .accessibilityIdentifier("pickupRow-" + pickup.id)
                    }
                }
                .listStyle(.plain)
                .refreshable { model.loadList() }
            }
            .navigationTitle("交签 · 待交接")
            .searchable(text: $model.searchText, prompt: "搜索取样项 / 申请单号")
            .onChange(of: model.searchText) { _, _ in model.loadList() }
            .toolbar {
                ToolbarItem(placement: .navigationBarTrailing) {
                    Button("刷新") { model.loadList() }
                }
            }
            .task { model.loadList() }
        }
    }

    private func siteLabel(_ site: String) -> String {
        switch site {
        case "SITE-Q": return "青杉"
        case "SITE-L": return "柳湾"
        case "SITE-W": return "梧里"
        case "SITE-H": return "荷汀"
        default: return site
        }
    }
}

struct PickupRow: View {
    let pickup: Pickup

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack {
                Text(pickup.id).font(.headline.monospaced())
                Spacer()
                Text(statusLabel)
                    .font(.caption)
                    .padding(.horizontal, 8)
                    .padding(.vertical, 3)
                    .background(statusColor.opacity(0.15))
                    .foregroundStyle(statusColor)
                    .clipShape(Capsule())
            }
            Text(pickup.siteName + " · " + pickup.specimenKind).font(.subheadline)
            Text("申请单 " + pickup.requesterCode + " · " + String(pickup.tubeCount)
                 + " 管" + (pickup.isReadOnly ? " · 只读" : ""))
                .font(.caption)
                .foregroundStyle(.secondary)
        }
        .padding(.vertical, 2)
    }

    private var statusLabel: String {
        switch pickup.status {
        case "pending": return "待收"
        case "collected": return "已采"
        case "handed_over": return "已交接"
        default: return "未知 " + pickup.status
        }
    }

    private var statusColor: Color {
        switch pickup.status {
        case "pending": return .orange
        case "collected": return .blue
        case "handed_over": return .green
        default: return .gray
        }
    }
}
