import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { Field, Modal } from "./components";
describe("Modal keyboard access", () => {
  it("names a SQL textarea from the visible label independently of its initial value", () => {
    render(
      <Field label="只读 SQL">
        <textarea defaultValue="SELECT COUNT(*) FROM v_observations" />
      </Field>,
    );
    const editor = screen.getByRole("textbox", {
      name: "只读 SQL",
    });
    expect(editor).toHaveAccessibleName("只读 SQL");
    const labelId = editor.getAttribute("aria-labelledby");
    expect(labelId).toBeTruthy();
    expect(document.getElementById(labelId!)).toHaveTextContent(/^只读 SQL$/);
  });
  it("keeps focus inside the dialog and restores the trigger on close", () => {
    const trigger = document.createElement("button");
    document.body.appendChild(trigger);
    trigger.focus();
    const view = render(
      <Modal title="键盘测试" onClose={vi.fn()}>
        <button>保存</button>
      </Modal>,
    );
    const close = screen.getByRole("button", { name: "关闭弹窗" });
    const save = screen.getByRole("button", { name: "保存" });
    expect(close).toHaveFocus();
    fireEvent.keyDown(document, { key: "Tab", shiftKey: true });
    expect(save).toHaveFocus();
    fireEvent.keyDown(document, { key: "Tab" });
    expect(close).toHaveFocus();
    view.unmount();
    expect(trigger).toHaveFocus();
    trigger.remove();
  });
  it("does not steal field focus when background data refreshes and uses the latest close callback", () => {
    const oldClose = vi.fn();
    const newClose = vi.fn();
    const content = (
      <Field label="保留焦点">
        <input defaultValue="真实导入" />
      </Field>
    );
    const view = render(
      <Modal title="导入" onClose={oldClose}>
        {content}
      </Modal>,
    );
    const input = screen.getByLabelText("保留焦点");
    input.focus();
    view.rerender(
      <Modal title="导入" onClose={newClose}>
        {content}
      </Modal>,
    );
    expect(input).toHaveFocus();
    fireEvent.keyDown(document, { key: "Escape" });
    expect(newClose).toHaveBeenCalledTimes(1);
    expect(oldClose).not.toHaveBeenCalled();
  });
});
