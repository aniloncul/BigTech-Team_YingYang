//
//  Item.swift
//  YingYang
//
//  Created by Anil Oncul on 28.11.26.
//

import Foundation
import SwiftData

@Model
final class Item {
    var timestamp: Date
    
    init(timestamp: Date) {
        self.timestamp = timestamp
    }
}
