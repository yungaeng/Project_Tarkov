#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <Windows.h>
#include <objidl.h>
#include <gdiplus.h>
#define GLFW_EXPOSE_NATIVE_WIN32
#include <GLFW/glfw3.h>
#include <GLFW/glfw3native.h>
#include "LoadingIndicator.h"
#include "../../Core/RuntimePaths.h"
#include "../../Core/AssetCatalog.h"
#include <algorithm>
#include <atomic>
#include <exception>
#include <string>
#include <thread>
#include <stdexcept>
#pragma comment(lib, "gdiplus.lib")
#pragma comment(lib, "gdi32.lib")

struct LoadingIndicator::Impl
{
    HWND game;
    HANDLE stop = CreateEventW(nullptr,TRUE,FALSE,nullptr);
    HANDLE created = CreateEventW(nullptr,TRUE,FALSE,nullptr);
    std::thread worker;
    std::exception_ptr failure;
    std::atomic<bool> ready{false}, accepted{false}, cancelled{false}, fullscreen{false};
    const bool mainAfterLoad;
    HWND actionButton=nullptr;
    HBITMAP frameBitmap=nullptr;
    static constexpr int ActionId=1001;
    HWND lastForeground=nullptr;
    unsigned phase=0;
    ULONGLONG animationStarted=0;
    std::unique_ptr<Gdiplus::Image> mainImage, loadingImage;
    void Join()
    {
        if (!worker.joinable()) return;
        const HANDLE thread=worker.native_handle();
        // Destroying an owned UI window can synchronously notify its owner.
        // Pump those notifications instead of deadlocking the owner in join().
        while (MsgWaitForMultipleObjects(1,&thread,FALSE,INFINITE,QS_ALLINPUT)!=WAIT_OBJECT_0) {
            MSG message{};
            while (PeekMessageW(&message,nullptr,0,0,PM_REMOVE)) {
                TranslateMessage(&message); DispatchMessageW(&message);
            }
        }
        worker.join();
    }

    explicit Impl(HWND gameWindow,bool mainMenu) : game(gameWindow),mainAfterLoad(mainMenu)
    {
        // The responsive presentation window replaces Windows' frozen-window
        // placeholder while synchronous resource creation owns the game thread.
        DisableProcessWindowsGhosting();
        if (!stop || !created) {
            if (stop) CloseHandle(stop);
            if (created) CloseHandle(created);
            throw std::runtime_error("Loading UI event creation failed");
        }
        try {
            worker=std::thread([this] {
                try { Run(); }
                catch (...) { failure=std::current_exception(); SetEvent(created); }
            });
            // Window activation may send messages back to the game thread.
            // Service them while the presentation thread creates its first frame.
            while (MsgWaitForMultipleObjects(1,&created,FALSE,INFINITE,QS_ALLINPUT)!=WAIT_OBJECT_0) {
                MSG message{};
                while (PeekMessageW(&message,nullptr,0,0,PM_REMOVE)) {
                    TranslateMessage(&message); DispatchMessageW(&message);
                }
            }
            if (failure) std::rethrow_exception(failure);
        } catch (...) {
            SetEvent(stop);
            Join();
            CloseHandle(stop); CloseHandle(created);
            throw;
        }
    }
    ~Impl()
    {
        SetEvent(stop);
        Join();
        CloseHandle(stop); CloseHandle(created);
    }
    void Activate()
    {
        // Never consume a confirmation while work or the first GPU draw is pending.
        if (Menu()) accepted=true;
    }
    bool Menu() const { return mainAfterLoad && ready.load(); }
    Gdiplus::RectF ButtonRect(HWND window) const
    {
        RECT r{}; GetClientRect(window,&r);
        const float s=(std::min)(r.right/1600.f,r.bottom/900.f);
        return {r.right*.085f,r.bottom*(Menu()?.53f:.64f),320*s,64*s};
    }
    void UpdateButton(HWND window)
    {
        if (!actionButton) return;
        if (!Menu()) { ShowWindow(actionButton,SW_HIDE); return; }
        const auto r=ButtonRect(window);
        SetWindowTextW(actionButton,L"게임 실행");
        SetWindowPos(actionButton,nullptr,int(r.X),int(r.Y),int(r.Width),int(r.Height),
            SWP_NOZORDER|SWP_NOACTIVATE|SWP_SHOWWINDOW);
    }
    void Position(HWND window)
    {
        const auto foreground=GetForegroundWindow();
        if (!IsWindow(game) || IsIconic(game) || (foreground!=game && foreground!=window)) {
            ShowWindow(window,SW_HIDE);
            lastForeground=nullptr;
            return;
        }
        RECT r{}; GetClientRect(game,&r);
        POINT origin{}; ClientToScreen(game,&origin);
        if (r.right<=0 || r.bottom<=0) return;
        RECT current{}; GetWindowRect(window,&current);
        if (!IsWindowVisible(window) || foreground!=lastForeground || current.left!=origin.x || current.top!=origin.y ||
            current.right-current.left!=r.right || current.bottom-current.top!=r.bottom)
            SetWindowPos(window,HWND_TOP,origin.x,origin.y,r.right,r.bottom,
                SWP_NOACTIVATE|SWP_NOOWNERZORDER|SWP_SHOWWINDOW);
        lastForeground=foreground;
    }
    void Paint(HWND window)
    {
        using namespace Gdiplus;
        PAINTSTRUCT paint{};
        const auto dc=BeginPaint(window,&paint);
        RECT client{}; GetClientRect(window,&client);
        const int width=(std::max)(1L,client.right),height=(std::max)(1L,client.bottom);
        Bitmap frame(width,height,PixelFormat32bppPARGB);
        {
        Graphics g(&frame);
        const bool done=ready.load();
        const bool menu=mainAfterLoad && done;
        g.SetInterpolationMode(InterpolationModeHighQualityBicubic);
        g.SetTextRenderingHint(TextRenderingHintAntiAliasGridFit);
        auto& image=menu?mainImage:loadingImage;
        const float cover=(std::max)(float(width)/image->GetWidth(),float(height)/image->GetHeight());
        g.DrawImage(image.get(),RectF((width-image->GetWidth()*cover)*.5f,
            (height-image->GetHeight()*cover)*.5f,image->GetWidth()*cover,image->GetHeight()*cover));
        LinearGradientBrush shade(Point(0,0),Point(width,0),Color(100,4,8,9),Color(12,4,8,9));
        g.FillRectangle(&shade,0,0,width,height);
        const float s=(std::min)(width/1600.f,height/900.f),x=width*.085f;
        FontFamily family(L"Malgun Gothic");
        auto text=[&](float y,float size,Color color,const std::wstring& label) {
            Font font(&family,(std::max)(1.f,size*s),FontStyleRegular,UnitPixel);
            SolidBrush ink(color);
            g.DrawString(label.c_str(),-1,&font,PointF(x,height*y),&ink);
        };
        if (menu) {
            text(.23f,16,Color(255,187,175,137),L"made by Pyeongswin");
            text(.285f,64,Color(255,235,232,216),L"PROJECT TARKOV");
            text(.39f,23,Color(255,185,190,181),L"준비하고, 살아남고, 탈출하라.");
            text(.70f,18,Color(255,182,187,178),L"준비 완료 · 게임 실행 버튼을 눌러 진입하세요.");
            text(.91f,14,Color(255,138,148,142),L"ENTER  게임 실행    /    ESC  종료");
        } else {
            text(.70f,34,Color(255,237,231,210),L"로딩중"+std::wstring(phase+1,L'.'));
        }
        // Only the ready main menu has a button. Loading never waits for input.
        if (menu) {
            const auto rect=ButtonRect(window);
            POINT cursor{}; GetCursorPos(&cursor); ScreenToClient(window,&cursor);
            const bool hovered=rect.Contains(float(cursor.x),float(cursor.y));
            SolidBrush panel(hovered?Color(245,64,69,52):Color(235,35,41,35));
            Pen border(hovered?Color(255,214,195,127):Color(255,91,102,93),1.f*s);
            SolidBrush accent(Color(255,187,175,137));
            g.FillRectangle(&panel,rect); g.DrawRectangle(&border,rect);
            g.FillRectangle(&accent,rect.X,rect.Y,3.f*s,rect.Height);
            Font font(&family,28*s,FontStyleRegular,UnitPixel);
            SolidBrush ink(Color(255,245,237,207));
            StringFormat centered;
            centered.SetAlignment(StringAlignmentCenter); centered.SetLineAlignment(StringAlignmentCenter);
            g.DrawString(L"게임 실행",-1,&font,rect,&centered,&ink);
        }
        } // Release the frame's drawing lock before copying it to the window DC.
        HBITMAP bitmap=nullptr;
        const auto bitmapStatus=frame.GetHBITMAP(Color(255,0,0,0),&bitmap);
        if (bitmapStatus==Ok) {
            if (frameBitmap) DeleteObject(frameBitmap);
            frameBitmap=bitmap;
            const auto buffer=CreateCompatibleDC(dc);
            const auto previous=SelectObject(buffer,bitmap);
            BitBlt(dc,0,0,width,height,buffer,0,0,SRCCOPY);
            SelectObject(buffer,previous); DeleteDC(buffer);
            if (actionButton) InvalidateRect(actionButton,nullptr,FALSE);
        }
        EndPaint(window,&paint);
    }
    static LRESULT CALLBACK Procedure(HWND window,UINT message,WPARAM w,LPARAM l)
    {
        auto* self=reinterpret_cast<Impl*>(GetWindowLongPtrW(window,GWLP_USERDATA));
        if (message==WM_NCCREATE) {
            self=static_cast<Impl*>(reinterpret_cast<CREATESTRUCTW*>(l)->lpCreateParams);
            SetWindowLongPtrW(window,GWLP_USERDATA,reinterpret_cast<LONG_PTR>(self));
        }
        if (!self) return DefWindowProcW(window,message,w,l);
        switch (message) {
        case WM_ERASEBKGND: return 1;
        case WM_MOUSEACTIVATE: return MA_ACTIVATE;
        case WM_PAINT: self->Paint(window); return 0;
        case WM_COMMAND:
            if (LOWORD(w)==ActionId && HIWORD(w)==BN_CLICKED) self->Activate();
            return 0;
        case WM_DRAWITEM: {
            const auto* item=reinterpret_cast<DRAWITEMSTRUCT*>(l);
            if (item->CtlID!=ActionId || !self->frameBitmap) return FALSE;
            const auto r=self->ButtonRect(window);
            const auto buffer=CreateCompatibleDC(item->hDC);
            const auto previous=SelectObject(buffer,self->frameBitmap);
            BitBlt(item->hDC,0,0,item->rcItem.right,item->rcItem.bottom,buffer,int(r.X),int(r.Y),SRCCOPY);
            SelectObject(buffer,previous); DeleteDC(buffer);
            if (item->itemState&(ODS_SELECTED|ODS_FOCUS)) DrawFocusRect(item->hDC,&item->rcItem);
            return TRUE;
        }
        case WM_KEYUP:
            if (w==VK_RETURN || w==VK_SPACE) { self->Activate(); InvalidateRect(window,nullptr,FALSE); }
            if (w==VK_F11) self->fullscreen=true;
            if (w!=VK_ESCAPE && w!='Q') return 0;
            [[fallthrough]];
        case WM_CLOSE:
            self->cancelled=true; return 0;
        }
        return DefWindowProcW(window,message,w,l);
    }
    void Run()
    {
        ULONG_PTR token=0;
        Gdiplus::GdiplusStartupInput input;
        if (Gdiplus::GdiplusStartup(&token,&input,nullptr)!=Gdiplus::Ok)
            throw std::runtime_error("Loading UI graphics initialization failed");
        struct Shutdown { ULONG_PTR token; ~Shutdown(){Gdiplus::GdiplusShutdown(token);} } shutdown{token};
        struct ResetImages {
            Impl* self;
            ~ResetImages(){self->loadingImage.reset();self->mainImage.reset();}
        } resetImages{this};
        auto load=[](const char* path) {
            auto image=std::make_unique<Gdiplus::Image>(RuntimePaths::Asset(path).c_str());
            if (image->GetLastStatus()!=Gdiplus::Ok) throw std::runtime_error("Missing startup UI image");
            return image;
        };
        mainImage=load(AssetCatalog::UI_main_menu_png);
        loadingImage=load(AssetCatalog::UI_loading_png);
        const auto instance=GetModuleHandleW(nullptr);
        static const ATOM atom=[instance] {
            WNDCLASSW cls{}; cls.lpfnWndProc=Procedure; cls.hInstance=instance;
            cls.hCursor=LoadCursor(nullptr,IDC_ARROW); cls.lpszClassName=L"ProjectTarkovLoadScreen";
            return RegisterClassW(&cls);
        }();
        if (!atom) throw std::runtime_error("Loading UI registration failed");
        const DWORD extendedStyle=WS_EX_TOOLWINDOW | (mainAfterLoad ? 0 : WS_EX_NOACTIVATE);
        const auto window=CreateWindowExW(extendedStyle,L"ProjectTarkovLoadScreen",
            L"프로젝트 타르코프 · 준비",WS_POPUP,0,0,1,1,nullptr,nullptr,instance,this);
        if (!window) throw std::runtime_error("Loading UI window creation failed");
        SetWindowLongPtrW(window,GWLP_HWNDPARENT,reinterpret_cast<LONG_PTR>(game));
        // Use a real Windows button for hit testing, focus, capture and click
        // notifications. Paint draws the same flat panel used by the game HUD.
        actionButton=CreateWindowExW(0,L"BUTTON",L"게임 실행",WS_CHILD|WS_TABSTOP|BS_OWNERDRAW,
            0,0,1,1,window,reinterpret_cast<HMENU>(static_cast<INT_PTR>(ActionId)),instance,nullptr);
        if (!actionButton) { DestroyWindow(window); throw std::runtime_error("Loading action button creation failed"); }
        animationStarted=GetTickCount64();
        Position(window);
        // Scene transitions only present progress; keep keyboard focus on the
        // game. The startup menu alone needs focus for its native button.
        if (mainAfterLoad && GetForegroundWindow()==game) SetForegroundWindow(window);
        InvalidateRect(window,nullptr,FALSE);
        UpdateWindow(window);
        SetEvent(created); // First frame is visible before the game starts loading.
        bool previousMenu=Menu();
        while (MsgWaitForMultipleObjects(1,&stop,FALSE,50,QS_ALLINPUT)!=WAIT_OBJECT_0) {
            MSG message{};
            while (PeekMessageW(&message,nullptr,0,0,PM_REMOVE)) {
                if (message.message==WM_KEYUP && (message.wParam==VK_RETURN || message.wParam==VK_ESCAPE ||
                    message.wParam=='Q' || message.wParam==VK_F11)) {
                    Procedure(window,message.message,message.wParam,message.lParam); continue;
                }
                TranslateMessage(&message); DispatchMessageW(&message);
            }
            // Advance on this thread's clock, independent of low-priority
            // WM_TIMER delivery or the busy game thread's window messages.
            const auto nextPhase=unsigned((GetTickCount64()-animationStarted)/400%3);
            const bool menu=Menu();
            if (ready.load()) {
                Position(window);
                UpdateButton(window);
            }
            // During loading the owned window already follows the owner's
            // visibility. Avoid owner-position calls that can wait on loading.
            if (nextPhase!=phase || menu!=previousMenu) {
                phase=nextPhase;
                previousMenu=menu;
                InvalidateRect(window,nullptr,FALSE);
                UpdateWindow(window);
            }
        }
        DestroyWindow(window);
        actionButton=nullptr;
        if (frameBitmap) DeleteObject(frameBitmap);
        frameBitmap=nullptr;
        loadingImage.reset(); mainImage.reset();
    }
};

LoadingIndicator::LoadingIndicator(GLFWwindow* window,bool mainMenu) : impl(std::make_unique<Impl>(glfwGetWin32Window(window),mainMenu)) {}
LoadingIndicator::~LoadingIndicator() = default;
void LoadingIndicator::Complete() { impl->ready=true; }
void LoadingIndicator::Activate() { if (impl->Menu()) impl->accepted=true; }
bool LoadingIndicator::Accepted() const { return impl->accepted.load() || (!impl->mainAfterLoad && impl->ready.load()); }
bool LoadingIndicator::Cancelled() const { return impl->cancelled.load(); }
bool LoadingIndicator::TakeFullscreenRequest() { return impl->fullscreen.exchange(false); }
