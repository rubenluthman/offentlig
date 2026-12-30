// The sheets that `engine_check.py cells` writes, and the pictures that `engine_check.py compare` reads.
#pragma once
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>

#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

struct Run {
    int x, baseline;
    std::wstring text;
};

struct Sheet {
    std::wstring style, part, family;
    int weight, italic, size, width, height, edge;
    std::vector<Run> runs;
    std::wstring name() const { return style + L"-" + part; }
};

[[noreturn]] inline void fail(const std::string& what) {
    std::cerr << what << "\n";
    std::exit(1);
}

inline std::string narrow(const std::wstring& text) {
    const int length = WideCharToMultiByte(CP_UTF8, 0, text.data(), static_cast<int>(text.size()), nullptr, 0, nullptr, nullptr);
    std::string out(length, '\0');
    WideCharToMultiByte(CP_UTF8, 0, text.data(), static_cast<int>(text.size()), out.data(), length, nullptr, nullptr);
    return out;
}

inline std::wstring widen(const std::string& text) {
    const int length = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, text.data(), static_cast<int>(text.size()), nullptr, 0);
    if (!length && !text.empty()) fail("a sheet is not UTF-8");
    std::wstring out(length, L'\0');
    MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, text.data(), static_cast<int>(text.size()), out.data(), length);
    return out;
}

inline std::vector<std::string> fields(const std::string& line) {
    std::vector<std::string> out;
    std::istringstream stream(line);
    for (std::string field; std::getline(stream, field, '\t');) out.push_back(field);
    return out;
}

inline std::vector<Sheet> read_sheets(const std::filesystem::path& folder) {
    std::vector<Sheet> sheets;
    for (const auto& entry : std::filesystem::directory_iterator(folder)) {
        if (entry.path().extension() != L".tsv") continue;
        std::ifstream file(entry.path(), std::ios::binary);
        std::string line;
        std::getline(file, line);
        const std::vector<std::string> head = fields(line);
        if (head.size() != 7) fail("the first line of " + entry.path().string() + " has " + std::to_string(head.size()) + " fields, not 7");
        Sheet sheet;
        const std::wstring stem = entry.path().stem().wstring();
        sheet.style = stem.substr(0, stem.rfind(L'-'));
        sheet.part = stem.substr(stem.rfind(L'-') + 1);
        sheet.family = widen(head[0]);
        int* const numbers[] = {&sheet.weight, &sheet.italic, &sheet.size, &sheet.width, &sheet.height, &sheet.edge};
        for (std::size_t i = 0; i < std::size(numbers); ++i) *numbers[i] = std::stoi(head[i + 1]);
        while (std::getline(file, line)) {
            const std::vector<std::string> run = fields(line);
            if (run.size() == 3) sheet.runs.push_back({std::stoi(run[0]), std::stoi(run[1]), widen(run[2])});
        }
        sheets.push_back(sheet);
    }
    if (sheets.empty()) fail("no sheets in " + folder.string());
    return sheets;
}

// The squares in the corners, which tell the script where the page lies in the picture.
inline std::array<RECT, 4> corners(const Sheet& sheet) {
    const LONG e = sheet.edge, w = sheet.width, h = sheet.height;
    return {RECT{0, 0, e, e}, RECT{w - e, 0, w, e}, RECT{0, h - e, e, h}, RECT{w - e, h - e, w, h}};
}

// Pixels are 0x00RRGGBB, the top row first.
inline void save_bitmap(const std::filesystem::path& path, const Sheet& sheet, const std::uint32_t* pixels) {
    const DWORD bytes = static_cast<DWORD>(sheet.width) * sheet.height * 4;
    BITMAPFILEHEADER head{0x4D42, static_cast<DWORD>(sizeof(BITMAPFILEHEADER) + sizeof(BITMAPINFOHEADER) + bytes), 0, 0,
                          sizeof(BITMAPFILEHEADER) + sizeof(BITMAPINFOHEADER)};
    BITMAPINFOHEADER info{sizeof(BITMAPINFOHEADER), sheet.width, -sheet.height, 1, 32, BI_RGB, bytes};
    std::ofstream file(path, std::ios::binary);
    file.write(reinterpret_cast<const char*>(&head), sizeof head);
    file.write(reinterpret_cast<const char*>(&info), sizeof info);
    file.write(reinterpret_cast<const char*>(pixels), bytes);
    if (!file) fail("could not write " + path.string());
}
