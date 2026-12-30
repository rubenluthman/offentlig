// Draws the sheets of `engine_check.py cells` through GDI, as older Windows programs do.
//     gdi.exe FONTS CELLS OUT      one picture per sheet, and metrics.tsv: what a program that asks GDI for the line height gets
#include "sheet.h"

static void draw(const Sheet& sheet, const std::filesystem::path& fonts, const std::filesystem::path& out, std::ofstream& metrics) {
    const std::wstring file = (fonts / (L"OffentligSans-" + sheet.style + L".ttf")).wstring();
    if (!AddFontResourceExW(file.c_str(), FR_PRIVATE, nullptr)) fail("GDI does not load " + narrow(file));

    BITMAPINFO info{};
    info.bmiHeader = {sizeof(BITMAPINFOHEADER), sheet.width, -sheet.height, 1, 32, BI_RGB};
    void* bits = nullptr;
    HDC dc = CreateCompatibleDC(nullptr);
    HBITMAP bitmap = CreateDIBSection(dc, &info, DIB_RGB_COLORS, &bits, nullptr, 0);
    if (!dc || !bitmap) fail("no bitmap to draw on");
    HGDIOBJ before = SelectObject(dc, bitmap);
    RECT all{0, 0, sheet.width, sheet.height};
    FillRect(dc, &all, static_cast<HBRUSH>(GetStockObject(WHITE_BRUSH)));

    // a negative height is the type size; a positive one would be the line height
    HFONT font = CreateFontW(-sheet.size, 0, 0, 0, sheet.weight, sheet.italic, FALSE, FALSE, DEFAULT_CHARSET, OUT_TT_ONLY_PRECIS,
                             CLIP_DEFAULT_PRECIS, ANTIALIASED_QUALITY, DEFAULT_PITCH | FF_DONTCARE, sheet.family.c_str());
    HGDIOBJ old = SelectObject(dc, font);
    wchar_t face[LF_FACESIZE] = L"";
    GetTextFaceW(dc, LF_FACESIZE, face);
    if (sheet.family != face) fail("GDI took the font " + narrow(face) + " for " + narrow(sheet.family));

    SetTextAlign(dc, TA_BASELINE | TA_LEFT);
    SetBkMode(dc, TRANSPARENT);
    SetTextColor(dc, RGB(0, 0, 0));
    for (const Run& run : sheet.runs) TextOutW(dc, run.x, run.baseline, run.text.c_str(), static_cast<int>(run.text.size()));

    if (sheet.part == L"0") {
        TEXTMETRICW measured{};
        GetTextMetricsW(dc, &measured);
        const double unit = 2000.0 / sheet.size;
        metrics << narrow(sheet.style) << "\twin\t" << measured.tmAscent * unit << "\t" << measured.tmDescent * unit << "\n";
    }

    HBRUSH square = CreateSolidBrush(RGB(255, 0, 255));
    for (const RECT& corner : corners(sheet)) FillRect(dc, &corner, square);
    GdiFlush();
    save_bitmap(out / (sheet.name() + L".bmp"), sheet, static_cast<const std::uint32_t*>(bits));

    DeleteObject(square);
    DeleteObject(SelectObject(dc, old));
    DeleteObject(SelectObject(dc, before));
    DeleteDC(dc);
    RemoveFontResourceExW(file.c_str(), FR_PRIVATE, nullptr);
}

int wmain(int count, wchar_t** arguments) {
    if (count != 4) fail("usage: gdi FONTS CELLS OUT");
    const std::filesystem::path out = arguments[3];
    std::filesystem::create_directories(out);
    std::ofstream metrics(out / "metrics.tsv", std::ios::binary);
    for (const Sheet& sheet : read_sheets(arguments[2])) draw(sheet, arguments[1], out, metrics);
    return 0;
}
