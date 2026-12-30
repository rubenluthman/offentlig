// Draws the sheets of `engine_check.py cells` through DirectWrite and Direct2D, as newer Windows programs do.
//     directwrite.exe FONTS CELLS OUT      one picture per sheet, and metrics.tsv: the ascent and descent DirectWrite reads
#include "sheet.h"

#include <d2d1.h>
#include <dwrite_3.h>
#include <wincodec.h>
#include <wrl/client.h>

using Microsoft::WRL::ComPtr;

static void check(HRESULT result, const char* what) {
    if (SUCCEEDED(result)) return;
    std::ostringstream message;
    message << what << " failed with 0x" << std::hex << static_cast<unsigned long>(result);
    fail(message.str());
}

struct Factories {
    ComPtr<ID2D1Factory> direct2d;
    ComPtr<IDWriteFactory5> write;
    ComPtr<IWICImagingFactory> imaging;
};

// The one font of a sheet as a collection of its own, so that nothing can fall back to an installed copy.
static ComPtr<IDWriteFontCollection1> collection(const Factories& with, const std::wstring& file) {
    ComPtr<IDWriteFontFile> font;
    check(with.write->CreateFontFileReference(file.c_str(), nullptr, &font), "reading the font");
    ComPtr<IDWriteFontSetBuilder1> builder;
    check(with.write->CreateFontSetBuilder(&builder), "CreateFontSetBuilder");
    check(builder->AddFontFile(font.Get()), "AddFontFile");
    ComPtr<IDWriteFontSet> set;
    check(builder->CreateFontSet(&set), "CreateFontSet");
    ComPtr<IDWriteFontCollection1> fonts;
    check(with.write->CreateFontCollectionFromFontSet(set.Get(), &fonts), "CreateFontCollectionFromFontSet");
    return fonts;
}

static void draw(const Factories& with, const Sheet& sheet, const std::filesystem::path& folder, const std::filesystem::path& out, std::ofstream& metrics) {
    const ComPtr<IDWriteFontCollection1> fonts = collection(with, (folder / (L"OffentligSans-" + sheet.style + L".ttf")).wstring());
    ComPtr<IDWriteFontFamily1> family;
    check(fonts->GetFontFamily(0, family.GetAddressOf()), "GetFontFamily");
    ComPtr<IDWriteFont3> font;
    check(family->GetFont(0, font.GetAddressOf()), "GetFont");
    ComPtr<IDWriteLocalizedStrings> names;
    check(family->GetFamilyNames(&names), "GetFamilyNames");
    UINT32 length = 0;
    check(names->GetStringLength(0, &length), "GetStringLength");
    std::wstring name(length + 1, L'\0');
    check(names->GetString(0, name.data(), length + 1), "GetString");
    name.resize(length);

    ComPtr<IDWriteTextFormat> format;
    check(with.write->CreateTextFormat(name.c_str(), fonts.Get(), font->GetWeight(), font->GetStyle(), font->GetStretch(),
                                       static_cast<float>(sheet.size), L"en", &format), "CreateTextFormat");
    check(format->SetWordWrapping(DWRITE_WORD_WRAPPING_NO_WRAP), "SetWordWrapping");

    ComPtr<IWICBitmap> bitmap;
    check(with.imaging->CreateBitmap(sheet.width, sheet.height, GUID_WICPixelFormat32bppPBGRA, WICBitmapCacheOnLoad, &bitmap), "CreateBitmap");
    ComPtr<ID2D1RenderTarget> target;
    // 96 dots per inch, so that one unit of Direct2D is one pixel of the picture
    const D2D1_RENDER_TARGET_PROPERTIES properties = D2D1::RenderTargetProperties(
        D2D1_RENDER_TARGET_TYPE_SOFTWARE, D2D1::PixelFormat(DXGI_FORMAT_B8G8R8A8_UNORM, D2D1_ALPHA_MODE_PREMULTIPLIED), 96.0f, 96.0f);
    check(with.direct2d->CreateWicBitmapRenderTarget(bitmap.Get(), properties, &target), "CreateWicBitmapRenderTarget");
    target->SetTextAntialiasMode(D2D1_TEXT_ANTIALIAS_MODE_GRAYSCALE);
    ComPtr<ID2D1SolidColorBrush> black, square;
    check(target->CreateSolidColorBrush(D2D1::ColorF(0.0f, 0.0f, 0.0f), &black), "CreateSolidColorBrush");
    check(target->CreateSolidColorBrush(D2D1::ColorF(1.0f, 0.0f, 1.0f), &square), "CreateSolidColorBrush");

    target->BeginDraw();
    target->Clear(D2D1::ColorF(1.0f, 1.0f, 1.0f));
    for (const Run& run : sheet.runs) {
        ComPtr<IDWriteTextLayout> layout;
        check(with.write->CreateTextLayout(run.text.c_str(), static_cast<UINT32>(run.text.size()), format.Get(), static_cast<float>(sheet.width),
                                           static_cast<float>(sheet.height), &layout), "CreateTextLayout");
        DWRITE_LINE_METRICS line{};
        UINT32 lines = 0;
        check(layout->GetLineMetrics(&line, 1, &lines), "GetLineMetrics");
        target->DrawTextLayout(D2D1::Point2F(static_cast<float>(run.x), static_cast<float>(run.baseline) - line.baseline), layout.Get(), black.Get());
    }
    for (const RECT& corner : corners(sheet))
        target->FillRectangle(D2D1::RectF(static_cast<float>(corner.left), static_cast<float>(corner.top), static_cast<float>(corner.right),
                                          static_cast<float>(corner.bottom)), square.Get());
    check(target->EndDraw(), "EndDraw");

    if (sheet.part == L"0") {
        DWRITE_FONT_METRICS1 measured{};
        font->GetMetrics(&measured);
        const double unit = 2000.0 / measured.designUnitsPerEm;
        metrics << narrow(sheet.style) << "\ttypo\t" << measured.ascent * unit << "\t" << measured.descent * unit << "\n";
    }

    std::vector<std::uint32_t> pixels(static_cast<std::size_t>(sheet.width) * sheet.height);
    check(bitmap->CopyPixels(nullptr, sheet.width * 4, static_cast<UINT>(pixels.size() * 4), reinterpret_cast<BYTE*>(pixels.data())), "CopyPixels");
    save_bitmap(out / (sheet.name() + L".bmp"), sheet, pixels.data());
}

int wmain(int count, wchar_t** arguments) {
    if (count != 4) fail("usage: directwrite FONTS CELLS OUT");
    check(CoInitializeEx(nullptr, COINIT_MULTITHREADED), "CoInitializeEx");
    Factories with;
    check(D2D1CreateFactory(D2D1_FACTORY_TYPE_SINGLE_THREADED, with.direct2d.GetAddressOf()), "D2D1CreateFactory");
    check(DWriteCreateFactory(DWRITE_FACTORY_TYPE_SHARED, __uuidof(IDWriteFactory5), reinterpret_cast<IUnknown**>(with.write.GetAddressOf())),
          "DWriteCreateFactory");
    check(CoCreateInstance(CLSID_WICImagingFactory, nullptr, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&with.imaging)), "CoCreateInstance");
    const std::filesystem::path out = arguments[3];
    std::filesystem::create_directories(out);
    std::ofstream metrics(out / "metrics.tsv", std::ios::binary);
    for (const Sheet& sheet : read_sheets(arguments[2])) draw(with, sheet, arguments[1], out, metrics);
    return 0;  // the process ends here, and COM with it
}
