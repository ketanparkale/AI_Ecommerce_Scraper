using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ProductIntelligence.Infrastructure.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddProductLevelPriceWatches : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropIndex(
                name: "IX_ProductWatches_ProductVariantId_IsActive",
                table: "ProductWatches");

            migrationBuilder.AlterColumn<Guid>(
                name: "ProductVariantId",
                table: "ProductWatches",
                type: "uniqueidentifier",
                nullable: true,
                oldClrType: typeof(Guid),
                oldType: "uniqueidentifier");

            migrationBuilder.AddColumn<Guid>(
                name: "ProductId",
                table: "ProductWatches",
                type: "uniqueidentifier",
                nullable: false,
                defaultValue: new Guid("00000000-0000-0000-0000-000000000000"));


            migrationBuilder.Sql(
                """
                UPDATE pw
                SET pw.ProductId = pv.ProductId
                FROM dbo.ProductWatches AS pw
                INNER JOIN dbo.ProductVariants AS pv
                    ON pv.Id = pw.ProductVariantId;

                IF EXISTS (
                    SELECT 1
                    FROM dbo.ProductWatches
                    WHERE ProductId = '00000000-0000-0000-0000-000000000000'
                )
                BEGIN
                    THROW 50001,
                        'Could not resolve ProductId for one or more existing product watches.',
                        1;
                END;
                """);
            migrationBuilder.AddColumn<decimal>(
                name: "CurrentPrice",
                table: "Products",
                type: "decimal(18,2)",
                precision: 18,
                scale: 2,
                nullable: true);

            migrationBuilder.AddColumn<DateTime>(
                name: "LastPriceUpdatedAtUtc",
                table: "Products",
                type: "datetime2",
                nullable: true);

            migrationBuilder.AddColumn<decimal>(
                name: "MaxPrice",
                table: "Products",
                type: "decimal(18,2)",
                precision: 18,
                scale: 2,
                nullable: true);

            migrationBuilder.AddColumn<decimal>(
                name: "MinPrice",
                table: "Products",
                type: "decimal(18,2)",
                precision: 18,
                scale: 2,
                nullable: true);

            migrationBuilder.CreateIndex(
                name: "IX_ProductWatches_ProductId_IsActive",
                table: "ProductWatches",
                columns: new[] { "ProductId", "IsActive" });

            migrationBuilder.CreateIndex(
                name: "IX_ProductWatches_ProductVariantId",
                table: "ProductWatches",
                column: "ProductVariantId");

            migrationBuilder.AddForeignKey(
                name: "FK_ProductWatches_Products_ProductId",
                table: "ProductWatches",
                column: "ProductId",
                principalTable: "Products",
                principalColumn: "Id",
                onDelete: ReferentialAction.NoAction);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropForeignKey(
                name: "FK_ProductWatches_Products_ProductId",
                table: "ProductWatches");

            migrationBuilder.DropIndex(
                name: "IX_ProductWatches_ProductId_IsActive",
                table: "ProductWatches");

            migrationBuilder.DropIndex(
                name: "IX_ProductWatches_ProductVariantId",
                table: "ProductWatches");

            migrationBuilder.DropColumn(
                name: "ProductId",
                table: "ProductWatches");

            migrationBuilder.DropColumn(
                name: "CurrentPrice",
                table: "Products");

            migrationBuilder.DropColumn(
                name: "LastPriceUpdatedAtUtc",
                table: "Products");

            migrationBuilder.DropColumn(
                name: "MaxPrice",
                table: "Products");

            migrationBuilder.DropColumn(
                name: "MinPrice",
                table: "Products");

            migrationBuilder.AlterColumn<Guid>(
                name: "ProductVariantId",
                table: "ProductWatches",
                type: "uniqueidentifier",
                nullable: false,
                defaultValue: new Guid("00000000-0000-0000-0000-000000000000"),
                oldClrType: typeof(Guid),
                oldType: "uniqueidentifier",
                oldNullable: true);

            migrationBuilder.CreateIndex(
                name: "IX_ProductWatches_ProductVariantId_IsActive",
                table: "ProductWatches",
                columns: new[] { "ProductVariantId", "IsActive" });
        }
    }
}
